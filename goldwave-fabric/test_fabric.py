"""
Comprehensive smoke, parity, and R01 adversarial regression test suite for Goldwave-Fabric v3.

Verifies:
  1. Persistent sliding-window Win32 IOCP direct NVMe write & read (FILE_FLAG_NO_BUFFERING).
  2. Dynamic Auto-Tier Router (`device_policy="auto"` vs `"cpu"`), Certified Exact & 2-Bit WHT parity.
  3. Online Streaming Bucketer (`GoldwaveBucketIngestor` + `seed_spherical_centroids`) on scrambled tokens.
  4. Adversarial negative control (pure i.i.d. noise -> 0% pruned, exact output).
  5. 3-Node Heterogeneous TCP Mesh + UDP Discovery + Live Peer-Kill Failover + K09 Round-1 leader
     dropout recomputation against exact surviving peers + global omission budget.
  6. HMAC-SHA256 challenge-response peer auth (accept & reject).
  7. K01: Delayed RTX 3090 H2D stream + double-buffered staging fence (0/65,536 wrong bytes with & without LRU).
  8. K02: Short-read/EOF beyond file end & concurrent close serialization (native & fallback readers).
  9. K03: Transactional SuperblockLRU rollback after injected read failure -> true reread (no stale byte-0 hit)
     + unique-page capacity guard with duplicate positions.
 10. K04/K05: Phase 3 multi-chunk tail masking (V=1 -> 1.000000 at 520 pages/512 slots) + 1-page prefill clamp.
 11. K06/K07: Real GoldwaveV3Engine cold decode (native AND force_fallback=True) + strict hot_cap guard + reset.

Flags:
  --require-native   Fail immediately if native C++ IOCP extension fails to load (never silently skip!).
  --skip-model       Skip HuggingFace model decode checks (for fast CI without cached model weights).
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import threading
import time
import types
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nvme_iocp import GoldwaveBucketIngestor, seed_spherical_centroids
from bench_fabric import build_nvme_store
from fabric_node import (
    GoldwaveLocalShard,
    GoldwavePeerServer,
    GoldwaveCoordinator,
    discover_lan_peers,
    online_softmax_merge,
    HEAD_DIM,
    PAGE_BYTES,
    TOKS_PER_PAGE,
    OP_WAVE_SEED,
)
from iocp_native import (
    PySuperblockLRU,
    create_superblock_lru,
    load_native_iocp,
    open_page_reader,
)


def _aligned_pinned(nbytes: int, pin: bool) -> torch.Tensor:
    raw = torch.empty(nbytes + 4096, dtype=torch.uint8, pin_memory=pin)
    off = (-raw.data_ptr()) % 4096
    return raw[off: off + nbytes]


def test_k01_delayed_stream_staging_fence(base_dir: str, require_native: bool) -> None:
    """K01: Delayed CUDA H2D stream + two distinct 64 KiB fetches MUST produce 0/65,536 wrong bytes (LRU on & off)."""
    if not torch.cuda.is_available():
        print("SKIP K01 CUDA staging fence test (no CUDA GPU)")
        return
    f_k01 = os.path.join(base_dir, "_test_k01_pages.bin")
    try:
        # Write 4 pages filled with distinct byte patterns (0x11, 0x22, 0x33, 0x44)
        with open(f_k01, "wb") as fh:
            for val in (0x11, 0x22, 0x33, 0x44):
                fh.write(bytes([val]) * PAGE_BYTES)

        for use_lru in (False, True):
            rdr, backend, _ = open_page_reader(f_k01, PAGE_BYTES, 16, require_native=require_native)
            try:
                # Construct lightweight v3-style fetcher reusing GoldwaveV3Engine._fetch_cold_to_gpu directly!
                from goldwave_v3_engine import GoldwaveV3Engine

                eng = object.__new__(GoldwaveV3Engine)
                eng.device = "cuda"
                eng.dtype = torch.bfloat16
                eng.n_kv = 2
                eng.head_dim = HEAD_DIM
                eng.require_native = require_native
                eng.force_fallback = False
                eng.reader = rdr
                eng.staging_u8 = []
                eng.staging_t = []
                eng.bank_events = []
                eng.bank_in_use = [False, False]
                eng._bank_idx = 0
                eng.staging_cap = 0
                eng._reset_stats()
                eng.configure_gpu_lru(16.0 if use_lru else 0.0, max_batch_pages=4)

                # Stall default CUDA stream with heavy matmul so non-blocking H2D of fetch 1 queues behind compute!
                a = torch.randn((2048, 2048), device="cuda", dtype=torch.float16)
                for _ in range(12):
                    _ = a @ a
                t1 = eng._fetch_cold_to_gpu([0])  # expects 0x11
                t2 = eng._fetch_cold_to_gpu([1])  # expects 0x22
                t3 = eng._fetch_cold_to_gpu([2])  # wraps back to bank 0 -> must wait for t1's event!
                torch.cuda.synchronize()
                b1 = t1.view(torch.uint8).cpu()
                b2 = t2.view(torch.uint8).cpu()
                b3 = t3.view(torch.uint8).cpu()
                wrong1 = int((b1 != 0x11).sum().item())
                wrong2 = int((b2 != 0x22).sum().item())
                wrong3 = int((b3 != 0x33).sum().item())
                assert wrong1 == 0 and wrong2 == 0 and wrong3 == 0, (
                    f"K01 staging corruption (lru={use_lru}, backend={backend}): wrong={wrong1},{wrong2},{wrong3}"
                )
            finally:
                rdr.close()
        print("PASS K01 delayed-stream staging fence (0/65536 wrong bytes with LRU off & on)")
    finally:
        if os.path.exists(f_k01):
            os.remove(f_k01)


def test_k02_k03_io_errors_and_transactional_lru(base_dir: str, require_native: bool) -> None:
    """K02: Short-read/EOF & concurrent close safety. K03: Failed fill rollback + unique capacity guard."""
    f_io = os.path.join(base_dir, "_test_k02_io.bin")
    try:
        with open(f_io, "wb") as fh:
            for val in range(1, 9):
                fh.write(bytes([val]) * PAGE_BYTES)

        # K02: Test BOTH native (if Windows) and fallback readers on EOF short-read & concurrent close!
        modes = [("native", False)] if os.name == "nt" else [("posix", False)]
        if os.name == "nt":
            modes.append(("fallback", True))

        for label, force_fb in modes:
            rdr, backend, _ = open_page_reader(
                f_io, PAGE_BYTES, 8, require_native=(require_native and not force_fb), force_fallback=force_fb
            )
            buf = _aligned_pinned(4 * PAGE_BYTES, pin=torch.cuda.is_available())
            try:
                # Valid read succeeds with exact page byte 8
                rdr.read_pages(buf.data_ptr(), 4, [(7, 0)])
                assert int(buf[0].item()) == 8

                # Out-of-bounds page (EOF / short read) MUST raise cleanly and drain!
                raised = False
                try:
                    rdr.read_pages(buf.data_ptr(), 4, [(0, 0), (99, 1)])
                except (OSError, EOFError, RuntimeError):
                    raised = True
                assert raised, f"K02 EOF read did not raise on {label} ({backend})"

                # Reader remains clean & usable after drained error!
                rdr.read_pages(buf.data_ptr(), 4, [(2, 0)])
                assert int(buf[0].item()) == 3

                # Concurrent close under load must serialize cleanly (never crash/UAF)
                errs: list[str] = []

                def _reader_loop():
                    for _ in range(10):
                        try:
                            rdr.read_pages(buf.data_ptr(), 4, [(0, 0), (1, 1)])
                        except (OSError, RuntimeError):
                            break
                        except BaseException as exc:
                            errs.append(repr(exc))
                            break

                th = threading.Thread(target=_reader_loop)
                th.start()
                time.sleep(0.002)
                rdr.close()
                th.join(timeout=5.0)
                assert not errs, f"K02 concurrent close unexpected error on {label}: {errs}"
            finally:
                rdr.close()

        # K03: Transactional SuperblockLRU rollback after injected read failure + unique capacity check
        lrus = [("py", PySuperblockLRU(4))]
        if os.name == "nt":
            nat = load_native_iocp(require_native=require_native)
            if nat is not None:
                lrus.append(("cpp", nat.SuperblockLRU(4)))

        for lname, lru in lrus:
            # Duplicate positions exceeding capacity (len=6, unique=3 <= 4) MUST succeed!
            s_dup, r_dup, u_dup, h_dup = lru.acquire([1, 2, 1, 3, 2, 1], True)
            assert h_dup == 0 and len(r_dup) == 3 and len(s_dup) == 6
            lru.reset()

            # Simulate injected read failure on page 7: acquire(commit=False) -> rollback_pending() -> retry MUST miss!
            s1, r1, u1, h1 = lru.acquire([7], False)
            assert h1 == 0 and len(r1) == 1
            lru.rollback_pending()
            assert lru.size() == 0
            s2, r2, u2, h2 = lru.acquire([7], False)
            assert h2 == 0 and len(r2) == 1, f"K03 failed fill became a cache hit on {lname}!"
            lru.commit_pending()
            s3, r3, u3, h3 = lru.acquire([7], False)
            assert h3 == 1 and len(r3) == 0, f"K03 committed fill failed to hit on {lname}!"

            # Even WITHOUT explicit rollback_pending(), an uncommitted fill MUST auto-rollback on next acquire!
            s4, r4, u4, h4 = lru.acquire([8], False)
            assert h4 == 0 and len(r4) == 1
            s5, r5, u5, h5 = lru.acquire([8], False)
            assert h5 == 0 and len(r5) == 1, f"K03 uncommitted fill leaked as hit on {lname}!"
            lru.commit_pending()

        print("PASS K02/K03 EOF drain, concurrent close, and transactional LRU rollback (Py & C++)")
    finally:
        if os.path.exists(f_io):
            os.remove(f_io)


def test_k04_k05_phase3_boundaries(skip_model: bool = False) -> None:
    """K04: Multi-chunk tail mask returns 1.0000 for constant V=1 at 520 pages/512 slots. K05: 1-page clamp."""
    if not torch.cuda.is_available():
        print("SKIP K04/K05 CUDA Phase 3 check (no CUDA GPU)")
        return
    try:
        import goldwave_llm_server as p3
    except ImportError:
        if skip_model:
            print("SKIP K04/K05 (--skip-model and transformers unavailable)")
            return
        raise

    class _FakeReader:
        def __init__(self, max_pages: int, page_bytes_tensor: torch.Tensor):
            self.max_pages = max_pages
            self._full = page_bytes_tensor

        def fetch_exact_order_to_gpu(self, pids: list[int]):
            return self._full[:len(pids)], len(pids) * PAGE_BYTES, 0

        def mark_compute_done(self, b: int):
            return None

    # K04: 8 heads, 520 pages total (65 pages/head), max_pages=512 -> forces multi-chunk branch!
    # Every valid token has K=0 (zero logits), V=1. Padded tail slots (last 64 of 128 on page 64) have K=0, V=0.
    Hkv, Hq, P, D = 8, 16, 65, HEAD_DIM
    tail_valid = 64
    page_kv = torch.zeros((P, 2, TOKS_PER_PAGE, D), dtype=torch.float16, device="cuda")
    page_kv[:, 1, :, :] = 1.0
    # Zero out padded tail values on the final page (index P-1)
    page_kv[P - 1, 1, tail_valid:, :] = 0.0
    page_u8 = page_kv.view(torch.uint8).reshape(P, PAGE_BYTES)

    cache = p3.FastNVMeOffloadedCache(num_layers=1, Hkv=Hkv, head_dim=D)
    cache.layer_wht_q[0] = torch.zeros((Hkv, P, D), dtype=torch.float16, device="cuda")
    cache.layer_head_page_start[0] = [h * P for h in range(Hkv)]
    cache.layer_head_page_count[0] = [P] * Hkv
    cache.layer_valid_mask_tail[0] = tail_valid
    cache.nvme_reader = _FakeReader(max_pages=512, page_bytes_tensor=page_u8)

    p3._P3_STATE["cache"] = cache
    p3._P3_STATE["keep_frac"] = 1.0
    q = torch.zeros((1, Hq, 1, D), dtype=torch.float16, device="cuda")
    hk = torch.zeros((1, Hkv, 16, D), dtype=torch.float16, device="cuda")
    hv = torch.ones((1, Hkv, 16, D), dtype=torch.float16, device="cuda")
    mod = types.SimpleNamespace(layer_idx=0)
    out, _ = p3.fast_batched_nvme_attention(mod, q, hk, hv, None)
    val = float(out.float().mean().item())
    assert abs(val - 1.0) < 1e-3, f"K04 multi-chunk attended to zero padding: got {val} != 1.0"

    # K05: 1-page prompt (P=1) at 5% keep_frac MUST clamp k_pages=1 instead of crashing topk(2)!
    cache1 = p3.FastNVMeOffloadedCache(num_layers=1, Hkv=Hkv, head_dim=D)
    cache1.layer_wht_q[0] = torch.zeros((Hkv, 1, D), dtype=torch.float16, device="cuda")
    cache1.layer_head_page_start[0] = list(range(Hkv))
    cache1.layer_head_page_count[0] = [1] * Hkv
    cache1.layer_valid_mask_tail[0] = 1
    cache1.nvme_reader = _FakeReader(max_pages=64, page_bytes_tensor=page_u8[:Hkv])
    p3._P3_STATE["cache"] = cache1
    p3._P3_STATE["keep_frac"] = 0.05
    out1, _ = p3.fast_batched_nvme_attention(mod, q, hk, hv, None)
    assert out1.shape == (1, 1, Hq, D)
    print(f"PASS K04/K05 Phase 3 multi-chunk tail mask (V=1 -> {val:.6f}) + 1-page 5% clamp")


def test_k06_k07_v3_model_decode_and_capacity(base_dir: str, require_native: bool, skip_model: bool) -> None:
    """K06: Strict hot_cap guard & reset. K07: Real v3 cold decode on BOTH native and force_fallback."""
    if skip_model or not torch.cuda.is_available():
        print("SKIP K06/K07 v3 model decode test")
        return
    try:
        from goldwave_v3_engine import GoldwaveV3Engine
    except ImportError:
        print("SKIP K06/K07 (transformers unavailable in this venv)")
        return

    model_id = "Qwen/Qwen2.5-1.5B-Instruct"
    f_m = os.path.join(base_dir, "_test_k06_v3.bin")
    try:
        # Test BOTH native (or posix) AND force_fallback=True end-to-end!
        for force_fb in (False, True) if os.name == "nt" else (False,):
            eng = GoldwaveV3Engine(
                model_id,
                f_m,
                max_gen=2,
                gpu_lru_mib=16.0,
                bucketed=True,
                require_native=(require_native and not force_fb),
                force_fallback=force_fb,
                local_files_only=True,
            )
            try:
                ids = torch.randint(10, 500, (1, 400), device="cuda", dtype=torch.long)
                logits, meta = eng.prefill_and_offload(ids)
                assert meta["pages_per_head"] == 2
                tok = logits.argmax(dim=-1)
                # Valid step 1 & step 2 (reaches hot_cap)
                tok = eng.decode_step(tok, k_pages=2).argmax(dim=-1)
                tok = eng.decode_step(tok, k_pages=2).argmax(dim=-1)
                assert eng.hot_len == eng.hot_cap
                # Step 3 MUST raise RuntimeError BEFORE mutating hot_len or length!
                saved_hot, saved_len = eng.hot_len, eng.length
                raised = False
                try:
                    eng.decode_step(tok, k_pages=2)
                except RuntimeError:
                    raised = True
                assert raised, "K06 decode_step did not reject past hot_cap!"
                assert eng.hot_len == saved_hot and eng.length == saved_len
                # reset_for_gen recovers cleanly
                eng.reset_for_gen()
                assert eng.hot_len == eng._hot_init_len
                _ = eng.decode_step(tok, k_pages=1)
            finally:
                eng.close()
        print("PASS K06/K07 real GoldwaveV3Engine cold decode (native + fallback) & strict hot_cap guard")
    finally:
        if os.path.exists(f_m):
            os.remove(f_m)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--require-native", action="store_true", help="Fail if native Win32 IOCP cannot load")
    ap.add_argument("--skip-model", action="store_true", help="Skip real HF model decode checks")
    args = ap.parse_args()

    import tempfile

    tmp_ctx = tempfile.TemporaryDirectory(prefix="gw_fabric_test_")
    base_dir = tmp_ctx.name
    files, shards, servers = [], [], []
    try:
        torch.manual_seed(123)
        Hq = 4
        q_base = torch.randn((1, HEAD_DIM), dtype=torch.float32)
        q = (q_base.repeat(Hq, 1) + torch.randn((Hq, HEAD_DIM), dtype=torch.float32) * 0.15).half()
        has_cuda = torch.cuda.is_available()
        pol_auto = "auto" if has_cuda else "cpu"

        # 1. Coherent 16 MiB store (256 x 64 KB superblocks)
        f1 = os.path.join(base_dir, "_smoke_coh.bin")
        files.append(f1)
        mu, w, r, _, _ = build_nvme_store(f1, 256, "coherent", q, [42, 43, 180, 181], seed=101)

        sh_auto = GoldwaveLocalShard(f1, mu, w, r, qd=32, device_policy=pol_auto)
        shards.append(sh_auto)
        ref, _ = sh_auto.full_exact_scan(q)

        out_c, st_c = sh_auto.query_local(q, mode="certified", eps=1e-3, n_seeds=4)
        err_c = (out_c - ref).abs().max().item()
        assert st_c["pruned_pct"] > 90.0 and err_c < 2e-3 and st_c["cert_bound"] <= 1e-3 + 1e-6
        print(f"PASS local certified auto-tier (tier={st_c['tier']}, pruned={st_c['pruned_pct']:.1f}%, cert={st_c['cert_bound']:.2e}, err={err_c:.2e})")

        out_s, st_s = sh_auto.query_local(q, mode="sketch", margin=6.5, n_seeds=4)
        err_s = (out_s - ref).abs().max().item()
        assert st_s["pruned_pct"] > 90.0 and err_s < 5e-3
        print(f"PASS local 2-bit WHT sketch auto-tier (tier={st_s['tier']}, pruned={st_s['pruned_pct']:.1f}%, err={err_s:.2e})")

        sh_cpu = GoldwaveLocalShard(f1, mu, w, r, qd=32, device_policy="cpu")
        shards.append(sh_cpu)
        out_cpu, st_cpu = sh_cpu.query_local(q, mode="sketch", margin=6.5, n_seeds=4)
        err_cpu = (out_cpu - ref.cpu()).abs().max().item()
        assert err_cpu < 5e-3 and st_cpu["tier"] == "cpu"
        print(f"PASS local CPU-only node (pruned={st_cpu['pruned_pct']:.1f}%, err={err_cpu:.2e})")

        # 2. Online Streaming Bucketer on completely shuffled unsorted data
        f_buck = os.path.join(base_dir, "_smoke_buck.bin")
        files.append(f_buck)
        dev_g = "cuda" if has_cuda else "cpu"
        gg = torch.Generator(device=dev_g).manual_seed(505)
        n_topics = 32
        topics = torch.randn((n_topics, HEAD_DIM), dtype=torch.float32, device=dev_g, generator=gg) * 1.15
        qm = q.float().mean(dim=0).to(dev_g)
        topics[7] = (qm / qm.norm() * math.sqrt(HEAD_DIM)) * 1.65
        t_ids = torch.randint(0, n_topics, (32768,), device=dev_g, generator=gg)
        k_scr = (topics[t_ids] + torch.randn((32768, HEAD_DIM), device=dev_g, generator=gg) * 0.12).half()
        v_scr = torch.randn((32768, HEAD_DIM), dtype=torch.float16, device=dev_g, generator=gg)

        cents = seed_spherical_centroids(k_scr[:2048], num_buckets=n_topics, iters=6, seed=505)
        ing = GoldwaveBucketIngestor(f_buck, centroids=cents, head_dim=HEAD_DIM, toks_per_page=TOKS_PER_PAGE)
        ing.ingest_batch(k_scr, v_scr)
        b_mu, b_w, b_r, b_vc = ing.finalize()
        assert int(b_vc.sum().item()) == 32768

        sh_b = GoldwaveLocalShard(f_buck, b_mu, b_w, b_r, valid_counts=b_vc, qd=32, device_policy=pol_auto)
        shards.append(sh_b)
        ref_b, _ = sh_b.full_exact_scan(q)
        out_b, st_b = sh_b.query_local(q, mode="certified", eps=1e-3, n_seeds=4)
        err_b = (out_b - ref_b).abs().max().item()
        assert st_b["pruned_pct"] > 80.0 and err_b < 2e-3
        print(f"PASS online streaming bucketer on scrambled data (pruned={st_b['pruned_pct']:.1f}%, err={err_b:.2e})")

        # 3. Adversarial negative control
        f_adv = os.path.join(base_dir, "_smoke_adv.bin")
        files.append(f_adv)
        ma, wa, ra, _, _ = build_nvme_store(f_adv, 128, "adversarial", q, [], seed=202)
        sh_adv = GoldwaveLocalShard(f_adv, ma, wa, ra, qd=32, device_policy=pol_auto)
        shards.append(sh_adv)
        ref_a, _ = sh_adv.full_exact_scan(q)
        out_a, st_a = sh_adv.query_local(q, mode="certified", eps=1e-3, n_seeds=4)
        assert st_a["pruned_pct"] < 5.0 and (out_a - ref_a).abs().max().item() < 2e-3
        print(f"PASS adversarial negative control (pruned={st_a['pruned_pct']:.1f}%, err={(out_a - ref_a).abs().max().item():.2e})")

        # 4. 3-Node Heterogeneous TCP Mesh + UDP Discovery + Live Peer-Kill + K09 Between-Round Leader Drop!
        f_p2 = os.path.join(base_dir, "_smoke_p2.bin")
        f_p3 = os.path.join(base_dir, "_smoke_p3.bin")
        files.extend([f_p2, f_p3])
        m2, w2, r2, _, _ = build_nvme_store(f_p2, 128, "coherent", q, [55, 56], seed=303)
        m3, w3, r3, _, _ = build_nvme_store(f_p3, 128, "coherent", q, [], seed=404)
        sh_p2 = GoldwaveLocalShard(f_p2, m2, w2, r2, qd=32, device_policy="cpu", shard_id=1)
        sh_p3 = GoldwaveLocalShard(f_p3, m3, w3, r3, qd=32, device_policy="cpu", shard_id=2)
        shards.extend([sh_p2, sh_p3])

        srv1 = GoldwavePeerServer(sh_auto, enable_beacon=True, beacon_port=49161)
        srv2 = GoldwavePeerServer(sh_p2)
        srv3 = GoldwavePeerServer(sh_p3)
        servers.extend([srv1, srv2, srv3])

        found = discover_lan_peers(beacon_port=49161, timeout_s=0.35, broadcast_addr="127.0.0.1")
        assert len(found) >= 1 and found[0]["port"] == srv1.port
        print(f"PASS UDP LAN discovery beacon (found {found[0]['node']} on port {found[0]['port']})")

        q_s = q.cpu().float() * (1.0 / math.sqrt(HEAD_DIM))
        o1, m1, l1, _, _ = sh_auto._eval_pages_online(q_s, list(range(256)))
        o2, m2_r, l2, _, _ = sh_p2._eval_pages_online(q_s, list(range(128)))
        o3, m3_r, l3, _, _ = sh_p3._eval_pages_online(q_s, list(range(128)))
        truth3, _, _ = online_softmax_merge([(o1, m1, l1), (o2, m2_r, l2), (o3, m3_r, l3)])
        truth2, _, _ = online_softmax_merge([(o1, m1, l1), (o2, m2_r, l2)])
        truth_no_leader, _, _ = online_softmax_merge([(o2, m2_r, l2), (o3, m3_r, l3)])

        coord = GoldwaveCoordinator([(srv1.host, srv1.port), (srv2.host, srv2.port), (srv3.host, srv3.port)], peer_timeout_s=1.0)
        try:
            net3, st3 = coord.query_network(q, mode="certified", eps=1e-3, n_seeds=4)
            err3 = (net3 - truth3).abs().max().item()
            assert err3 < 2e-3 and st3["wire_bytes"] < 16384 and st3["peers_healthy"] == 3 and st3["certified_mass_bound_ok"]
            print(f"PASS 3-node mesh + global mass bound (wire={st3['wire_bytes']} B, ratio={st3['global_omitted_mass_ratio']:.2e}, err={err3:.2e})")

            # K09: Drop Round-1 leader (peer 1) BETWEEN Round 1 and Round 2!
            class _DropLeaderServer(GoldwavePeerServer):
                def _handle_conn(self, conn):
                    import struct
                    from fabric_node import recv_frame, send_frame, OP_SEED_ACK
                    op, payload, _ = recv_frame(conn)
                    if op == OP_WAVE_SEED:
                        Hq_l, mode_id, n_seeds, eps_l, margin_l = struct.unpack("!IBHff", payload[:15])
                        q_l = torch.frombuffer(bytearray(payload[15:]), dtype=torch.float16).view(Hq_l, HEAD_DIM).clone()
                        ctx_l = self.shard.wave_seed_phase(q_l, mode="certified", n_seeds=n_seeds)
                        non_seed = int(self.shard.valid_counts[ctx_l["U_rem"][0].cpu() > -1e8].sum().item())
                        # Advertise a giant leader seed maximum (+40 logits above everyone!) then drop connection!
                        giant_m = ctx_l["m_seed"].float() + 40.0
                        ack = (
                            struct.pack("!IQQ", Hq_l, ctx_l["seed_nvme_bytes"], non_seed)
                            + giant_m.numpy().tobytes()
                            + ctx_l["l_seed"].float().numpy().tobytes()
                            + ctx_l["max_rem_u"].float().numpy().tobytes()
                            + ctx_l["q_shift"].float().numpy().tobytes()
                        )
                        send_frame(conn, OP_SEED_ACK, ack)
                    conn.close()

            srv_drop = _DropLeaderServer(sh_auto)
            servers.append(srv_drop)
            coord_k09 = GoldwaveCoordinator([(srv_drop.host, srv_drop.port), (srv2.host, srv2.port), (srv3.host, srv3.port)], peer_timeout_s=1.0)
            try:
                net_drop, st_drop = coord_k09.query_network(q, mode="certified", eps=1e-3, n_seeds=4)
                err_drop = (net_drop - truth_no_leader).abs().max().item()
                assert st_drop["recomputed_after_dropout"] is True
                assert st_drop["peers_healthy"] == 2 and st_drop["certified_mass_bound_ok"]
                assert err_drop < 2e-3, f"K09 between-round leader drop corrupted survivors: err={err_drop}"
                print(f"PASS K09 between-round leader dropout recomputed cleanly (err={err_drop:.2e}, ratio={st_drop['global_omitted_mass_ratio']:.2e})")
            finally:
                coord_k09.close()

            srv3.close()
            time.sleep(0.05)
            net2, st2 = coord.query_network(q, mode="certified", eps=1e-3, n_seeds=4)
            err2 = (net2 - truth2).abs().max().item()
            assert st2["peers_healthy"] == 2 and st2["peers_failed"] == 1 and err2 < 2e-3
            print(f"PASS live mid-session peer-kill failover (healthy=2/3, failed=1, err={err2:.2e})")
        finally:
            coord.close()

        # 5. Authenticated WAN-Ready Peer
        srv_auth = GoldwavePeerServer(sh_p2, auth_token="test-shared-secret")
        servers.append(srv_auth)
        coord_ok = GoldwaveCoordinator([(srv_auth.host, srv_auth.port)], peer_timeout_s=1.0, auth_token="test-shared-secret")
        coord_bad = GoldwaveCoordinator([(srv_auth.host, srv_auth.port)], peer_timeout_s=0.5, auth_token="wrong-secret")
        try:
            _, st_auth = coord_ok.query_network(q, mode="certified", eps=1e-3, n_seeds=4)
            assert st_auth["peers_healthy"] == 1
            assert coord_bad.conns[0] is None
            print("PASS HMAC-SHA256 peer auth (valid token accepted, wrong token rejected)")
        finally:
            coord_ok.close()
            coord_bad.close()

        # 6. Native C++ IOCP byte-exact parity (never silently skipped when --require-native!)
        nat = load_native_iocp(require_native=args.require_native)
        if nat is not None:
            rdr = nat.IOCPFileReader(os.path.abspath(f1), 65536, 32)
            try:
                aligned_p = _aligned_pinned(16 * 65536, pin=has_cuda)
                test_pids = [0, 42, 43, 180, 181, 255]
                rdr.read_pages(aligned_p.data_ptr(), 16, [(pid, i) for i, pid in enumerate(test_pids)])
                py_pages = []
                sh_auto.reader.stream_pages_sliding(
                    test_pids,
                    lambda buf, n, pids: py_pages.append(buf.clone()),
                    force_cpu=True,
                )
                py_cat = torch.cat(py_pages, dim=0).view(-1)
                assert torch.equal(aligned_p[:len(test_pids) * 65536], py_cat)
            finally:
                rdr.close()
            lru = create_superblock_lru(4, require_native=args.require_native)
            s1, r1, u1, h1 = lru.acquire([10, 20, 30])
            assert h1 == 0 and len(r1) == 3 and s1 == [0, 1, 2]
            s2, r2, u2, h2 = lru.acquire([20, 30, 40, 50])
            assert h2 == 2 and len(r2) == 2 and s2[0] == 1 and s2[1] == 2 and 0 in s2
            print("PASS v3 native C++ IOCPFileReader byte-exact parity + SuperblockLRU hit protection")

        # 7. R01 K01-K07 adversarial regression suite
        test_k01_delayed_stream_staging_fence(base_dir, args.require_native)
        test_k02_k03_io_errors_and_transactional_lru(base_dir, args.require_native)
        test_k04_k05_phase3_boundaries(args.skip_model)
        test_k06_k07_v3_model_decode_and_capacity(base_dir, args.require_native, args.skip_model)

        print("ALL GOLDWAVE-FABRIC V3 + R01 REGRESSION TESTS PASSED.")
    finally:
        for s in servers:
            s.close()
        for sh in shards:
            sh.close()
        for fp in files:
            if os.path.exists(fp):
                try:
                    os.remove(fp)
                except OSError:
                    pass
        tmp_ctx.cleanup()


if __name__ == "__main__":
    main()
