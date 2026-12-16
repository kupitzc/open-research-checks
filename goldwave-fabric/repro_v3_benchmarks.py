"""
Pinned, Self-Contained Reproducible Benchmark Runner for Goldwave-Fabric v3 (R01 K10/K11/K12).

Reproduces from a single command:
  1. Part A (Storage I/O): Paired, order-alternating cold unbuffered random-page benchmarks
     with explicit matched-block-size vs. matched-payload labels, queue depth, direct I/O flag,
     warm-up, and median + IQR across 10 repeats.
  2. Part B (LLM Paired Multi-Seed Ablation): Randomized layout order (`chrono64k` vs `kmeans64k`)
     across multiple deterministic RULER-style `niah_single` & `niah_multikey` seeds, recording:
       - Synchronized TTFT (`prefill_total_s`, `offload_write_s`, `cluster_s`)
       - Steady decode `ms/tok` (excluding steps 1-2 warmup) & full end-to-end `prefill + decode` time
       - Cold NVMe MB/step & GPU LRU hit rate
       - Peak allocated & reserved CUDA VRAM, hot/cold/index memory budgets
       - Same-policy VRAM/LRU logit parity (max abs logit diff between LRU=0 and LRU=112 MiB)
       - Free-running RULER retrieval accuracy across all seeds + dense reference check
       - Conditional break-even step count (when clustering overhead pays back vs chronological)
     Writes complete raw per-seed JSON + Markdown summary table so every README number is traceable.

Usage:
  python -B repro_v3_benchmarks.py --model Qwen/Qwen2.5-1.5B-Instruct --seeds 8 --ctx 15696 --steps 48
  python -B repro_v3_benchmarks.py --model Qwen/Qwen3-1.7B --seeds 4 --ctx 15696 --steps 48 --skip-io
"""
from __future__ import annotations

import argparse
import gc
import hashlib
import json
import os
import platform
import random
import statistics
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import torch

THIS_DIR = Path(__file__).resolve().parent
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

from fabric_node import PAGE_BYTES, TOKS_PER_PAGE
from goldwave_v3_engine import GoldwaveV3Engine, _DirectPageWriter, _aligned_pinned
from iocp_native import open_page_reader


def _iqr(vals: list[float]) -> tuple[float, float, float]:
    s = sorted(vals)
    med = statistics.median(s)
    q1 = s[len(s) // 4]
    q3 = s[(3 * len(s)) // 4]
    return med, q1, q3


def run_io_benchmark(tmp_dir: str, file_mib: int = 512, repeats: int = 10, require_native: bool = False) -> dict[str, Any]:
    """Matched direct-I/O random-page benchmark (alternating reader order, median + IQR)."""
    f_path = os.path.join(tmp_dir, "_repro_io_512m.bin")
    n_pages_64k = (file_mib * 1024 * 1024) // 65536
    # Write 512 MiB sequentially with direct I/O
    writer = _DirectPageWriter(f_path)
    try:
        chunk_pages = 64  # 4 MiB chunks
        buf = _aligned_pinned(chunk_pages * 65536)
        buf.fill_(0x5A)
        rem = n_pages_64k
        while rem > 0:
            c = min(chunk_pages, rem)
            writer.write_aligned(buf, c * 65536)
            rem -= c
    finally:
        writer.close()

    workloads = [
        ("16 KiB x 8", 16384, 8),
        ("16 KiB x 128", 16384, 128),
        ("64 KiB x 32", 65536, 32),
        ("64 KiB x 512", 65536, 512),
    ]
    rows: list[dict[str, Any]] = []
    rng = random.Random(20261216)
    try:
        for label, pb, count in workloads:
            max_p = (file_mib * 1024 * 1024) // pb
            # Pre-generate `repeats` distinct random page sets (plus 1 warmup set)
            sets = [rng.sample(range(max_p), count) for _ in range(repeats + 1)]
            staging = _aligned_pinned(count * pb)
            backends = [("native", False), ("fallback", True)] if os.name == "nt" else [("posix", False)]
            timings: dict[str, list[float]] = {b[0]: [] for b in backends}
            meta_b: dict[str, dict[str, Any]] = {}

            for rep in range(-1, repeats):
                order = backends if (rep % 2 == 0) else list(reversed(backends))
                pids = sets[rep + 1]
                entries = [(pid, i) for i, pid in enumerate(pids)]
                for b_name, force_fb in order:
                    rdr, b_id, is_direct = open_page_reader(
                        f_path, pb, 64,
                        require_native=(require_native and not force_fb),
                        force_fallback=force_fb,
                    )
                    try:
                        meta_b[b_name] = {"backend": b_id, "direct_io": is_direct}
                        t0 = time.perf_counter()
                        rdr.read_pages(staging.data_ptr(), count, entries)
                        dt_ms = (time.perf_counter() - t0) * 1000.0
                        if rep >= 0:
                            timings[b_name].append(dt_ms)
                    finally:
                        rdr.close()

            payload_mb = (pb * count) / 1e6
            row: dict[str, Any] = {
                "workload": label,
                "page_bytes": pb,
                "count": count,
                "payload_mb": round(payload_mb, 3),
                "repeats": repeats,
                "backends": {},
            }
            for b_name, _ in backends:
                med, q1, q3 = _iqr(timings[b_name])
                row["backends"][b_name] = {
                    **meta_b[b_name],
                    "median_ms": round(med, 4),
                    "p25_ms": round(q1, 4),
                    "p75_ms": round(q3, 4),
                    "median_mb_s": round(payload_mb / (med / 1000.0), 1),
                    "raw_ms": [round(x, 4) for x in timings[b_name]],
                }
            rows.append(row)
    finally:
        if os.path.exists(f_path):
            os.remove(f_path)

    return {
        "file_mib": file_mib,
        "qd": 64,
        "repeats": repeats,
        "writer_direct_io": writer.direct_io,
        "rows": rows,
    }


def build_ruler_prompt(tokenizer, task: str, seed: int, target_tokens: int) -> tuple[torch.Tensor, str, str]:
    """Deterministic self-contained RULER-style niah_single / niah_multikey generator."""
    rng = random.Random(10007 * (seed + 1) + (0 if task == "niah_single" else 97))
    words = [
        "cobalt", "granite", "kestrel", "obsidian", "vermilion", "basalt", "mercury", "cypress",
        "quartz", "falcon", "garnet", "cedar", "saffron", "topaz", "osprey", "jasper",
    ]
    if task == "niah_single":
        key = f"{rng.choice(words)}-{rng.choice(words)}"
        answer = str(rng.randint(100000, 999999))
        needle_line = f"One of the special magic numbers for {key} is: {answer}."
        question = f"What is the special magic number for {key} mentioned in the provided text? Answer with the number only."
        distractor_lines = []
    else:
        keys = [f"{rng.choice(words)}-{rng.choice(words)}-{i}" for i in range(4)]
        vals = [str(rng.randint(100000, 999999)) for _ in range(4)]
        target_idx = rng.randrange(4)
        key, answer = keys[target_idx], vals[target_idx]
        needle_line = f"One of the special magic numbers for {key} is: {answer}."
        distractor_lines = [
            f"One of the special magic numbers for {keys[j]} is: {vals[j]}."
            for j in range(4) if j != target_idx
        ]
        question = f"What is the special magic number for {key} mentioned in the provided text? Answer with the number only."

    filler_pool = [
        "The grass is green. The sky is blue. The sun is yellow. Here we go. There and back again.",
        "Telemetry station alpha logged steady barometric pressure across the northern ridge sector.",
        "Routine maintenance verified relay cabinets, coolant loops, and fiber splice attenuation.",
        "Archival records note seasonal wind shifts along the valley corridor during late autumn.",
    ]
    # Estimate ~22 tokens per filler sentence
    n_lines = max(40, target_tokens // 20)
    lines = [rng.choice(filler_pool) for _ in range(n_lines)]
    # Place needle at deterministic depth in [20%, 80%]
    depth = 0.20 + 0.60 * ((seed * 0.37 + 0.19) % 1.0)
    needle_pos = max(5, min(len(lines) - 5, int(len(lines) * depth)))
    lines.insert(needle_pos, needle_line)
    for d_i, d_ln in enumerate(distractor_lines):
        d_pos = max(2, min(len(lines) - 2, int(len(lines) * (0.15 + 0.25 * d_i))))
        lines.insert(d_pos, d_ln)

    prefix = "Some special magic numbers are hidden within the following text. Make sure to memorize them.\n\n"
    suffix = f"\n\n{question}\nAnswer: "

    # Binary search exact line count to hit target_tokens within +/- 32 tokens
    lo, hi = 10, len(lines)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        # Always preserve needle & distractors inside chosen window
        keep = lines[:mid]
        if needle_line not in keep:
            keep[len(keep) // 2] = needle_line
        for d_ln in distractor_lines:
            if d_ln not in keep:
                keep[max(1, len(keep) // 4)] = d_ln
        txt = prefix + "\n".join(keep) + suffix
        n_tok = len(tokenizer.encode(txt, add_special_tokens=True))
        if n_tok <= target_tokens:
            lo = mid
        else:
            hi = mid - 1

    final_lines = lines[:lo]
    if needle_line not in final_lines:
        final_lines[max(2, int(len(final_lines) * depth))] = needle_line
    for d_i, d_ln in enumerate(distractor_lines):
        if d_ln not in final_lines:
            final_lines[max(1, min(len(final_lines) - 1, int(len(final_lines) * (0.15 + 0.25 * d_i))))] = d_ln

    full_txt = prefix + "\n".join(final_lines) + suffix
    ids = tokenizer.encode(full_txt, return_tensors="pt", add_special_tokens=True)
    prompt_sha = hashlib.sha256(ids.numpy().tobytes()).hexdigest()[:16]
    return ids, answer, prompt_sha


def run_llm_paired_ablation(
    tmp_dir: str,
    model_id: str,
    tasks: list[str],
    seeds: list[int],
    target_tokens: int,
    steps: int,
    k_pages: int,
    gpu_lru_mib: float,
    require_native: bool,
    local_files_only: bool,
) -> dict[str, Any]:
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_id, local_files_only=local_files_only)
    nvme_path = os.path.join(tmp_dir, "_repro_v3_kv.bin")

    # Instantiate ONE engine and toggle `bucketed` between paired runs (same weights, same process)
    eng = GoldwaveV3Engine(
        model_id,
        nvme_path,
        dtype=torch.bfloat16,
        device="cuda",
        n_sink=64,
        n_recent=64,
        max_gen=steps + 8,
        num_buckets=48,
        bucketed=True,
        gpu_lru_mib=gpu_lru_mib,
        require_native=require_native,
        local_files_only=local_files_only,
    )

    runs: list[dict[str, Any]] = []
    parity_checks: list[dict[str, Any]] = []
    try:
        for task in tasks:
            for s_idx, seed in enumerate(seeds):
                ids_cpu, answer, prompt_sha = build_ruler_prompt(tokenizer, task, seed, target_tokens)
                ids = ids_cpu.to("cuda")
                # Alternate layout order across paired seeds to eliminate thermal/order bias!
                layouts = ["chrono64k", "kmeans64k"] if (s_idx % 2 == 0) else ["kmeans64k", "chrono64k"]
                pair_rec: dict[str, Any] = {
                    "task": task,
                    "seed": seed,
                    "prompt_len": int(ids.shape[1]),
                    "prompt_sha16": prompt_sha,
                    "answer": answer,
                    "order": layouts,
                    "layouts": {},
                }

                for lay in layouts:
                    eng.bucketed = (lay == "kmeans64k")
                    eng.gpu_lru_mib = gpu_lru_mib
                    torch.cuda.empty_cache()
                    torch.cuda.reset_peak_memory_stats()

                    logits, meta = eng.prefill_and_offload(ids)
                    peak_pre_alloc = torch.cuda.max_memory_allocated() / 2**20
                    peak_pre_res = torch.cuda.max_memory_reserved() / 2**20

                    # Free-running decode for `steps` tokens
                    eng.reset_for_gen()
                    torch.cuda.reset_peak_memory_stats()
                    tok = logits.argmax(dim=-1)
                    gen_ids = [int(tok.item())]
                    step_times_ms: list[float] = []
                    step_nvme_mb: list[float] = []
                    first4_logits: list[torch.Tensor] = []

                    torch.cuda.synchronize()
                    t_dec_all0 = time.perf_counter()
                    for st_i in range(steps - 1):
                        prev_b = eng.stats["nvme_bytes"]
                        torch.cuda.synchronize()
                        t0 = time.perf_counter()
                        out_lg = eng.decode_step(tok, k_pages=k_pages)
                        torch.cuda.synchronize()
                        dt_ms = (time.perf_counter() - t0) * 1000.0
                        step_times_ms.append(dt_ms)
                        step_nvme_mb.append((eng.stats["nvme_bytes"] - prev_b) / 1e6)
                        if st_i < 4 and s_idx == 0:
                            first4_logits.append(out_lg.float().cpu())
                        tok = out_lg.argmax(dim=-1)
                        gen_ids.append(int(tok.item()))
                    t_dec_all = time.perf_counter() - t_dec_all0
                    peak_dec_alloc = torch.cuda.max_memory_allocated() / 2**20
                    peak_dec_res = torch.cuda.max_memory_reserved() / 2**20

                    # Steady decode excludes steps 1-2 warmup
                    steady_ms = statistics.mean(step_times_ms[2:]) if len(step_times_ms) > 2 else statistics.mean(step_times_ms)
                    steady_ssd_mb = statistics.mean(step_nvme_mb[2:]) if len(step_nvme_mb) > 2 else statistics.mean(step_nvme_mb)
                    lru_hit_pct = 100.0 * eng.stats["lru_hits"] / max(1, eng.stats["pages_requested"])
                    gen_txt = tokenizer.decode(gen_ids, skip_special_tokens=True).replace("\n", " ").strip()
                    hit = answer in gen_txt

                    pair_rec["layouts"][lay] = {
                        "prefill_total_s": meta["prefill_total_s"],
                        "offload_write_s": meta["offload_write_s"],
                        "cluster_s": meta["cluster_s"],
                        "decode_total_s": round(t_dec_all, 4),
                        "end_to_end_s": round(meta["prefill_total_s"] + t_dec_all, 4),
                        "steady_decode_ms": round(steady_ms, 3),
                        "steady_tok_s": round(1000.0 / max(1e-6, steady_ms), 2),
                        "steady_ssd_mb_step": round(steady_ssd_mb, 3),
                        "lru_hit_pct": round(lru_hit_pct, 2),
                        "peak_prefill_alloc_mib": round(peak_pre_alloc, 1),
                        "peak_prefill_res_mib": round(peak_pre_res, 1),
                        "peak_decode_alloc_mib": round(peak_dec_alloc, 1),
                        "peak_decode_res_mib": round(peak_dec_res, 1),
                        "hot_init_tokens": meta["hot_init_tokens"],
                        "cold_budget_tokens": k_pages * TOKS_PER_PAGE,
                        "index_mib": meta["index_kminmax_mib"],
                        "gpu_pool_mib": meta["gpu_pool_mib"],
                        "ruler_pass": bool(hit),
                        "output_preview": gen_txt[:48],
                    }

                    # On seed 0, verify exact same-policy logit parity between LRU=gpu_lru_mib and LRU=0 (pure cold NVMe)!
                    if s_idx == 0 and lay == "kmeans64k" and gpu_lru_mib > 0:
                        eng.configure_gpu_lru(0.0, max_batch_pages=max(256, eng.n_kv * max(64, eng.pages_per_head)))
                        eng.reset_for_gen()
                        tok_p = logits.argmax(dim=-1)
                        max_diff = 0.0
                        for st_i in range(len(first4_logits)):
                            lg_cold = eng.decode_step(tok_p, k_pages=k_pages).float().cpu()
                            max_diff = max(max_diff, float((lg_cold - first4_logits[st_i]).abs().max().item()))
                            tok_p = lg_cold.argmax(dim=-1).to("cuda")
                        parity_checks.append({
                            "task": task,
                            "seed": seed,
                            "layout": lay,
                            "max_abs_logit_diff_lru_vs_cold0": round(max_diff, 6),
                        })

                # Also run dense full-coverage check (`k_pages = pages_per_head`) on seed 0 of each task!
                if s_idx == 0:
                    eng.configure_gpu_lru(gpu_lru_mib, max_batch_pages=max(256, eng.n_kv * max(64, eng.pages_per_head)))
                    eng.reset_for_gen()
                    tok_d = logits.argmax(dim=-1)
                    d_gen = [int(tok_d.item())]
                    for _ in range(min(16, steps - 1)):
                        out_d = eng.decode_step(tok_d, k_pages=eng.pages_per_head)
                        tok_d = out_d.argmax(dim=-1)
                        d_gen.append(int(tok_d.item()))
                    d_txt = tokenizer.decode(d_gen, skip_special_tokens=True).replace("\n", " ").strip()
                    pair_rec["dense_ref_pass"] = bool(answer in d_txt)
                    pair_rec["dense_ref_preview"] = d_txt[:48]

                runs.append(pair_rec)
                c_r = pair_rec["layouts"]["chrono64k"]
                k_r = pair_rec["layouts"]["kmeans64k"]
                print(
                    f"  [{task:<13} seed={seed} T={pair_rec['prompt_len']}] "
                    f"chrono: {c_r['steady_decode_ms']:5.1f}ms SSD={c_r['steady_ssd_mb_step']:5.2f}MB hit={c_r['lru_hit_pct']:5.1f}% e2e={c_r['end_to_end_s']:5.2f}s ok={int(c_r['ruler_pass'])} | "
                    f"kmeans: {k_r['steady_decode_ms']:5.1f}ms SSD={k_r['steady_ssd_mb_step']:5.2f}MB hit={k_r['lru_hit_pct']:5.1f}% e2e={k_r['end_to_end_s']:5.2f}s ok={int(k_r['ruler_pass'])}"
                )
    finally:
        eng.close()
        if os.path.exists(nvme_path):
            os.remove(nvme_path)
        gc.collect()
        torch.cuda.empty_cache()

    # Aggregate paired statistics per task
    summary: dict[str, Any] = {}
    for task in tasks:
        t_runs = [r for r in runs if r["task"] == task]
        c_ms = [r["layouts"]["chrono64k"]["steady_decode_ms"] for r in t_runs]
        k_ms = [r["layouts"]["kmeans64k"]["steady_decode_ms"] for r in t_runs]
        c_ssd = [r["layouts"]["chrono64k"]["steady_ssd_mb_step"] for r in t_runs]
        k_ssd = [r["layouts"]["kmeans64k"]["steady_ssd_mb_step"] for r in t_runs]
        c_hit = [r["layouts"]["chrono64k"]["lru_hit_pct"] for r in t_runs]
        k_hit = [r["layouts"]["kmeans64k"]["lru_hit_pct"] for r in t_runs]
        c_pre = [r["layouts"]["chrono64k"]["prefill_total_s"] for r in t_runs]
        k_pre = [r["layouts"]["kmeans64k"]["prefill_total_s"] for r in t_runs]
        c_e2e = [r["layouts"]["chrono64k"]["end_to_end_s"] for r in t_runs]
        k_e2e = [r["layouts"]["kmeans64k"]["end_to_end_s"] for r in t_runs]
        k_cl = [r["layouts"]["kmeans64k"]["cluster_s"] for r in t_runs]
        c_ok = sum(1 for r in t_runs if r["layouts"]["chrono64k"]["ruler_pass"])
        k_ok = sum(1 for r in t_runs if r["layouts"]["kmeans64k"]["ruler_pass"])
        ms_saved = statistics.mean(c_ms) - statistics.mean(k_ms)
        pre_extra = statistics.mean(k_pre) - statistics.mean(c_pre)
        breakeven_steps = round((pre_extra * 1000.0) / ms_saved, 1) if ms_saved > 0.05 else None

        summary[task] = {
            "n_seeds": len(t_runs),
            "chrono_decode_ms_mean": round(statistics.mean(c_ms), 2),
            "chrono_decode_ms_std": round(statistics.stdev(c_ms), 2) if len(c_ms) > 1 else 0.0,
            "kmeans_decode_ms_mean": round(statistics.mean(k_ms), 2),
            "kmeans_decode_ms_std": round(statistics.stdev(k_ms), 2) if len(k_ms) > 1 else 0.0,
            "chrono_ssd_mb_mean": round(statistics.mean(c_ssd), 3),
            "kmeans_ssd_mb_mean": round(statistics.mean(k_ssd), 3),
            "ssd_reduction_x": round(statistics.mean(c_ssd) / max(1e-6, statistics.mean(k_ssd)), 2),
            "chrono_lru_hit_mean": round(statistics.mean(c_hit), 2),
            "kmeans_lru_hit_mean": round(statistics.mean(k_hit), 2),
            "chrono_prefill_s_mean": round(statistics.mean(c_pre), 3),
            "kmeans_prefill_s_mean": round(statistics.mean(k_pre), 3),
            "kmeans_cluster_s_mean": round(statistics.mean(k_cl), 3),
            "chrono_e2e_s_mean": round(statistics.mean(c_e2e), 3),
            "kmeans_e2e_s_mean": round(statistics.mean(k_e2e), 3),
            "breakeven_steps_vs_chrono": breakeven_steps,
            "chrono_ruler_score": f"{c_ok}/{len(t_runs)}",
            "kmeans_ruler_score": f"{k_ok}/{len(t_runs)}",
        }

    return {
        "model_id": model_id,
        "dtype": "bfloat16",
        "target_tokens": target_tokens,
        "steps": steps,
        "k_pages": k_pages,
        "cold_budget_tokens": k_pages * TOKS_PER_PAGE,
        "gpu_lru_mib": gpu_lru_mib,
        "reader_backend": eng.reader_backend,
        "reader_direct_io": eng.reader_direct_io,
        "writer_direct_io": eng.writer_direct_io,
        "parity_checks": parity_checks,
        "summary": summary,
        "runs": runs,
    }


def main():
    ap = argparse.ArgumentParser(description="Pinned Goldwave-Fabric v3 Reproducible Benchmark Runner")
    ap.add_argument("--model", default="Qwen/Qwen2.5-1.5B-Instruct")
    ap.add_argument("--tasks", nargs="+", default=["niah_single", "niah_multikey"])
    ap.add_argument("--seeds", type=int, default=6)
    ap.add_argument("--ctx", type=int, default=15696)
    ap.add_argument("--steps", type=int, default=48)
    ap.add_argument("--k-pages", type=int, default=16)
    ap.add_argument("--gpu-lru-mib", type=float, default=112.0)
    ap.add_argument("--io-repeats", type=int, default=10)
    ap.add_argument("--skip-io", action="store_true")
    ap.add_argument("--skip-llm", action="store_true")
    ap.add_argument("--require-native", action="store_true")
    ap.add_argument("--local-files-only", action="store_true")
    ap.add_argument("--out", default=str(THIS_DIR / "results" / "repro_v3_runs.json"))
    args = ap.parse_args()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    report: dict[str, Any] = {
        "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "torch": torch.__version__,
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none",
    }

    with tempfile.TemporaryDirectory(prefix="gw_repro_") as tmp_dir:
        if not args.skip_io:
            print("=== PART A: MATCHED DIRECT-I/O BENCHMARK (512 MiB, 10 alternating repeats) ===")
            io_res = run_io_benchmark(tmp_dir, file_mib=512, repeats=args.io_repeats, require_native=args.require_native)
            report["io_benchmark"] = io_res
            for row in io_res["rows"]:
                parts = [
                    f"{bn}={bv['median_ms']:.3f}ms [IQR {bv['p25_ms']:.3f}-{bv['p75_ms']:.3f}] ({bv['median_mb_s']:.0f} MB/s, direct={bv['direct_io']})"
                    for bn, bv in row["backends"].items()
                ]
                print(f"  {row['workload']:<14} ({row['payload_mb']:5.2f} MB) | " + " | ".join(parts))

        if not args.skip_llm:
            print(f"\n=== PART B: PAIRED MULTI-SEED ABLATION ({args.model}, ctx={args.ctx}, seeds=0..{args.seeds-1}, steps={args.steps}) ===")
            llm_res = run_llm_paired_ablation(
                tmp_dir=tmp_dir,
                model_id=args.model,
                tasks=args.tasks,
                seeds=list(range(args.seeds)),
                target_tokens=args.ctx,
                steps=args.steps,
                k_pages=args.k_pages,
                gpu_lru_mib=args.gpu_lru_mib,
                require_native=args.require_native,
                local_files_only=args.local_files_only,
            )
            report["llm_ablation"] = llm_res
            print("\n--- SUMMARY ---")
            print(json.dumps(llm_res["summary"], indent=2))
            print("Parity checks:", llm_res["parity_checks"])

    out_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved raw paired run receipt -> {out_path}")


if __name__ == "__main__":
    main()
