"""
Goldwave-Fabric Real-Hardware End-to-End Benchmark (1.50 GiB Real NVMe Store + RTX 3090 + 4-Node TCP Network)
Demonstrates and benchmarks the unified Wave-Particle interchange across ALL 4 PC/Network tiers:
  - GPU HBM2e (RTX 3090, ~830 GB/s)
  - CPU L3 (Ryzen 9 3900X 64 MB, ~416 GB/s) & DDR4 Pinned Ring (~42 GB/s R / 25.5 GB/s RW)
  - PCIe Gen4 x16 Pinned DMA (~26.3 GB/s)
  - Direct Unbuffered Async NVMe via Win32 IOCP (WD SN550, ~2.37 GB/s @ 64 KB QD=64)
  - Upgradeable 4-Node Heterogeneous (2 GPU + 2 CPU-only) TCP Network Fabric!

All temporary NVMe store files are written with FILE_FLAG_NO_BUFFERING (zero OS RAM cache
cheating!) and deleted unconditionally in finally:.
"""
import math
import os
import sys
import time
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nvme_iocp import write_direct_aligned
from fabric_node import (
    GoldwaveLocalShard,
    GoldwavePeerServer,
    GoldwaveCoordinator,
    PAGE_BYTES,
    TOKS_PER_PAGE,
    HEAD_DIM,
)


def build_nvme_store(path: str, num_pages: int, regime: str, q_ref: torch.Tensor,
                     needle_pages: list[int], seed: int = 2026):
    """
    Generates `num_pages` aligned 64 KB superblocks (each = 128 FP16 (K, V) 128D particles)
    and streams them directly to NVMe via FILE_FLAG_NO_BUFFERING (cold OS cache!).
    Also computes exact FP16-safe Tier-1 Superblock Wave Directory (mu_b, w_b, r_b).
    """
    g = torch.Generator(device="cuda").manual_seed(seed)
    mu_list = torch.empty((num_pages, HEAD_DIM), dtype=torch.float16)
    w_list  = torch.empty((num_pages, HEAD_DIM), dtype=torch.float16)
    r_list  = torch.empty((num_pages,), dtype=torch.float32)

    needle_set = set(needle_pages)
    q_mean = q_ref.float().mean(dim=0, keepdim=True).to("cuda")  # [1, 128]
    q_mean = q_mean / q_mean.norm() * math.sqrt(HEAD_DIM)

    batch_pages = 64  # 4 MiB per direct NVMe write (sector-aligned!)
    pin_buf = torch.empty((batch_pages, 2, TOKS_PER_PAGE, HEAD_DIM), dtype=torch.float16, pin_memory=True)

    def gen_chunks():
        for p0 in range(0, num_pages, batch_pages):
            cnt = min(batch_pages, num_pages - p0)
            if regime == "coherent":
                # Coherent bucketed 64 KB NVMe superblocks: each page shares a topic centroid + tight intra-page jitter
                centroids = torch.randn((cnt, 1, HEAD_DIM), dtype=torch.float32, device="cuda", generator=g) * 1.15
                for i in range(cnt):
                    if (p0 + i) in needle_set:
                        # Plant high-resonance superblocks matching q_ref!
                        centroids[i, 0] = q_mean[0] * 1.65 + torch.randn(HEAD_DIM, device="cuda", generator=g) * 0.15
                k_f = centroids + torch.randn((cnt, TOKS_PER_PAGE, HEAD_DIM), dtype=torch.float32, device="cuda", generator=g) * 0.12
            elif regime == "adversarial":
                # Pure i.i.d. unstructured Gaussian noise — hard negative control!
                k_f = torch.randn((cnt, TOKS_PER_PAGE, HEAD_DIM), dtype=torch.float32, device="cuda", generator=g)
            else:
                raise ValueError(regime)

            k_h = k_f.half()
            v_h = torch.randn((cnt, TOKS_PER_PAGE, HEAD_DIM), dtype=torch.float16, device="cuda", generator=g)

            # Exact FP16-safe superblock envelope (mu_b snapped to FP16 first!)
            mu = k_h.float().mean(dim=1).half()
            diff = k_h.float() - mu.float().unsqueeze(1)
            w = (diff.abs().max(dim=1).values * 1.004 + 1e-4).half()
            r = diff.norm(dim=-1).max(dim=1).values * 1.002 + 1e-4

            mu_list[p0:p0 + cnt] = mu.cpu()
            w_list[p0:p0 + cnt] = w.cpu()
            r_list[p0:p0 + cnt] = r.cpu()

            pin_buf[:cnt, 0].copy_(k_h, non_blocking=False)
            pin_buf[:cnt, 1].copy_(v_h, non_blocking=False)
            yield pin_buf[:cnt]

    t0 = time.perf_counter()
    written = write_direct_aligned(path, gen_chunks())
    dt = time.perf_counter() - t0
    return mu_list, w_list, r_list, written, dt


def naive_buffered_full_scan(path: str, q: torch.Tensor, num_pages: int):
    """
    Baseline 1: Standard Python buffered file read -> pageable CPU RAM -> PyTorch GPU copy
    (what ordinary Python/PyTorch out-of-core scripts do without IOCP or pinned rings!).
    """
    t0 = time.perf_counter()
    Hq = q.shape[0]
    qf = (q.to("cuda", dtype=torch.float32) * (1.0 / math.sqrt(HEAD_DIM)))
    m = torch.full((Hq,), -1e30, dtype=torch.float32, device="cuda")
    l = torch.zeros((Hq,), dtype=torch.float32, device="cuda")
    o = torch.zeros((Hq, HEAD_DIM), dtype=torch.float32, device="cuda")

    chunk_pages = 64  # 4 MiB reads
    chunk_bytes = chunk_pages * PAGE_BYTES
    with open(path, "rb") as f:
        rem = num_pages
        while rem > 0:
            take = min(chunk_pages, rem)
            raw = f.read(take * PAGE_BYTES)
            # Pageable CPU tensor -> synchronous H2D bounce copy!
            t_cpu = torch.frombuffer(bytearray(raw), dtype=torch.float16).view(take, 2, TOKS_PER_PAGE, HEAD_DIM)
            kv = t_cpu.to("cuda")
            k = kv[:, 0].reshape(-1, HEAD_DIM).float()
            v = kv[:, 1].reshape(-1, HEAD_DIM).float()
            logits = qf @ k.T
            m_blk = logits.max(dim=-1).values
            m_new = torch.maximum(m, m_blk)
            alpha = torch.where(l > 0, torch.exp(m - m_new), torch.zeros_like(m_new))
            p = torch.exp(logits - m_new.unsqueeze(-1))
            l = l * alpha + p.sum(dim=-1)
            o = o * alpha.unsqueeze(-1) + (p @ v)
            m = m_new
            rem -= take
    out = (o / l.clamp(min=1e-30).unsqueeze(-1)).half()
    torch.cuda.synchronize()
    return out, (time.perf_counter() - t0) * 1000.0


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    files_to_clean = []
    shards_to_close = []
    servers_to_close = []

    try:
        Hq = 4
        g_q = torch.Generator().manual_seed(777)
        q_base = torch.randn((1, HEAD_DIM), dtype=torch.float32, generator=g_q)
        q = (q_base.repeat(Hq, 1) + torch.randn((Hq, HEAD_DIM), dtype=torch.float32, generator=g_q) * 0.15).half()

        # =====================================================================
        # REGIME 1: REAL 1.50 GiB COLD NVMe STORE (24,576 x 64 KB = 3,145,728 PARTICLES)
        # =====================================================================
        num_pages = 24576  # 1.50 GiB exactly (1,610,612,736 bytes!)
        needle_pages = [3100, 3101, 3102, 3103, 14200, 14201, 14202, 14203]
        f_main = os.path.join(base_dir, "_tmp_store_1p5gb.bin")
        files_to_clean.append(f_main)

        print("=" * 98)
        print(f"REGIME 1: REAL 1.50 GiB COLD NVMe STORE ({num_pages:,} x 64KB = {num_pages*TOKS_PER_PAGE:,} 128D FP16 KV PARTICLES)")
        print("=" * 98)
        mu_b, w_b, r_b, written, w_dt = build_nvme_store(f_main, num_pages, "coherent", q, needle_pages)
        print(f"Built direct unbuffered NVMe store: {written/1e9:.2f} GB in {w_dt:.2f}s ({written/1e9/w_dt:.2f} GB/s)")
        print(f"  Tier-1 Certified Envelope Dir : {num_pages*516/1e6:6.2f} MB (127x smaller than NVMe)")
        print(f"  Tier-1 2-Bit WHT Wave Sketch  : {num_pages*34/1e6:6.2f} MB (1,927x smaller -> fits inside CPU L3 & GPU L2!)")

        # 1a. Baseline 1: Naive buffered Python -> pageable RAM -> GPU (run FIRST while file is cold!)
        out_naive, ms_naive = naive_buffered_full_scan(f_main, q, num_pages)
        print(f"\n  [Baseline 1] Naive Buffered Read -> Pageable RAM -> GPU : {ms_naive:7.1f} ms  ({written/1e6/ms_naive*1000:6.1f} MB/s)")

        # 1b. Baseline 2: Goldwave-Fabric Exact Dense 3-Way Pipeline (IOCP QD64 -> Pinned -> PCIe -> GPU, 0% skipped!)
        shard_gpu = GoldwaveLocalShard(f_main, mu_b, w_b, r_b, qd=64, use_cuda=True)
        shards_to_close.append(shard_gpu)
        out_dense, st_dense = shard_gpu.full_exact_scan(q)
        err_dense = (out_dense - out_naive).abs().max().item()
        print(f"  [Baseline 2] Exact 3-Way IOCP->Pinned->PCIe->GPU (0%)   : {st_dense['ms']:7.1f} ms  "
              f"({st_dense['nvme_bytes']/1e6/st_dense['ms']*1000:6.1f} MB/s, {ms_naive/st_dense['ms']:4.2f}x vs naive) | err={err_dense:.2e}")

        # 1c. Goldwave-Fabric Local — Certified Exact (eps=1e-3, GPU)
        # Warm up GPU kernels once, then average 5 clean unbuffered runs (every run hits REAL NVMe via NO_BUFFERING!)
        _ = shard_gpu.query_local(q, mode="certified", eps=1e-3, n_seeds=8)
        ms_list = []
        for _ in range(5):
            out_cert, st_cert = shard_gpu.query_local(q, mode="certified", eps=1e-3, n_seeds=8)
            ms_list.append(st_cert["total_ms"])
        ms_cert = sum(ms_list) / len(ms_list)
        err_cert = (out_cert - out_dense).abs().max().item()
        print(f"  [GW-Fabric]  Certified Exact (GPU, eps=1e-3)            : {ms_cert:7.2f} ms  "
              f"({ms_naive/ms_cert:5.1f}x vs naive, {st_dense['ms']/ms_cert:5.1f}x vs exact) | "
              f"NVMe={st_cert['nvme_bytes']/1e6:5.2f} MB (pruned {st_cert['pruned_pct']:5.2f}%) | cert={st_cert['cert_bound']:.2e} err={err_cert:.2e}")

        # 1d. Goldwave-Fabric Local — 2-Bit WHT Wave-Sketch (GPU, 1,927x compressed directory!)
        _ = shard_gpu.query_local(q, mode="sketch", margin=6.5, n_seeds=8)
        ms_list = []
        for _ in range(5):
            out_sk, st_sk = shard_gpu.query_local(q, mode="sketch", margin=6.5, n_seeds=8)
            ms_list.append(st_sk["total_ms"])
        ms_sk = sum(ms_list) / len(ms_list)
        err_sk = (out_sk - out_dense).abs().max().item()
        print(f"  [GW-Fabric]  2-Bit WHT Sketch (GPU, 0.84MB L2 dir)      : {ms_sk:7.2f} ms  "
              f"({ms_naive/ms_sk:5.1f}x vs naive, {st_dense['ms']/ms_sk:5.1f}x vs exact) | "
              f"NVMe={st_sk['nvme_bytes']/1e6:5.2f} MB (pruned {st_sk['pruned_pct']:5.2f}%) | err={err_sk:.2e}")

        # 1e. Goldwave-Fabric CPU-Only Mode (Ryzen 9 3900X 64MB L3 + Win32 IOCP NVMe, ZERO GPU!)
        shard_cpu = GoldwaveLocalShard(f_main, mu_b, w_b, r_b, qd=64, use_cuda=False)
        shards_to_close.append(shard_cpu)
        _ = shard_cpu.query_local(q, mode="sketch", margin=6.5, n_seeds=8)
        ms_list = []
        for _ in range(5):
            out_cpu, st_cpu = shard_cpu.query_local(q, mode="sketch", margin=6.5, n_seeds=8)
            ms_list.append(st_cpu["total_ms"])
        ms_cpu = sum(ms_list) / len(ms_list)
        err_cpu = (out_cpu.cuda() - out_dense).abs().max().item()
        print(f"  [GW-Fabric]  CPU-Only Node (Ryzen 3900X L3 + IOCP NVMe) : {ms_cpu:7.2f} ms  "
              f"({ms_naive/ms_cpu:5.1f}x vs naive, ZERO GPU!) | "
              f"NVMe={st_cpu['nvme_bytes']/1e6:5.2f} MB (pruned {st_cpu['pruned_pct']:5.2f}%) | err={err_cpu:.2e}")

        shard_gpu.close()
        shard_cpu.close()
        os.remove(f_main)
        files_to_clean.remove(f_main)

        # =====================================================================
        # REGIME 2: ADVERSARIAL NEGATIVE CONTROL (512 MiB PURE i.i.d. NOISE ON NVMe)
        # =====================================================================
        n_adv = 8192  # 512 MiB
        f_adv = os.path.join(base_dir, "_tmp_adv_512mb.bin")
        files_to_clean.append(f_adv)
        print("\n" + "=" * 98)
        print(f"REGIME 2: ADVERSARIAL NEGATIVE CONTROL (512 MiB = {n_adv:,} x 64KB PURE i.i.d. GAUSSIAN NOISE ON NVMe)")
        print("=" * 98)
        mu_a, w_a, r_a, _, _ = build_nvme_store(f_adv, n_adv, "adversarial", q, [])
        shard_adv = GoldwaveLocalShard(f_adv, mu_a, w_a, r_a, qd=64, use_cuda=True)
        shards_to_close.append(shard_adv)
        out_adv_ref, st_adv_ref = shard_adv.full_exact_scan(q)
        out_adv_gw, st_adv_gw = shard_adv.query_local(q, mode="certified", eps=1e-3, n_seeds=8)
        err_adv = (out_adv_gw - out_adv_ref).abs().max().item()
        print(f"  Exact 3-Way IOCP Dense : {st_adv_ref['ms']:6.1f} ms ({st_adv_ref['nvme_bytes']/1e6/st_adv_ref['ms']*1000:6.1f} MB/s)")
        print(f"  GW-Fabric Certified    : {st_adv_gw['total_ms']:6.1f} ms ({st_adv_gw['total_ms']/st_adv_ref['ms']:.2f}x) | "
              f"pruned={st_adv_gw['pruned_pct']:4.1f}% (SAFE FALLBACK!) | cert={st_adv_gw['cert_bound']:.2e} err={err_adv:.2e}")
        shard_adv.close()
        os.remove(f_adv)
        files_to_clean.remove(f_adv)

        # =====================================================================
        # REGIME 3: UPGRADEABLE 4-NODE HETEROGENEOUS TCP NETWORK FABRIC (1.50 GiB TOTAL!)
        #   2 GPU Peer Nodes (RTX 3090) + 2 Pure-CPU Peer Nodes (Ryzen 3900X) over live TCP!
        # =====================================================================
        print("\n" + "=" * 98)
        print("REGIME 3: 4-NODE HETEROGENEOUS TCP NETWORK FABRIC (2 GPU + 2 CPU-ONLY PEERS, 1.50 GiB TOTAL NVMe)")
        print("=" * 98)
        n_peers = 4
        pages_per_peer = 6144  # 384 MiB per peer -> 4 x 384 MiB = 1.50 GiB total!
        peer_files = []
        peer_shards = []
        peer_servers = []
        peer_refs = []

        # Scenario A: Hot data lives ONLY on Peer 1 (Peers 0, 2, 3 are cold -> whole-peer pruning!)
        # Scenario B: Distributed needles on Peer 1 (GPU) AND Peer 3 (CPU-only) -> cross-node exact merge!
        peer_needles = {0: [], 1: [1200, 1201, 1202, 1203], 2: [], 3: [4400, 4401, 4402, 4403]}
        for pid in range(n_peers):
            pf = os.path.join(base_dir, f"_tmp_peer_{pid}.bin")
            files_to_clean.append(pf)
            peer_files.append(pf)
            m_p, w_p, r_p, _, _ = build_nvme_store(pf, pages_per_peer, "coherent", q, peer_needles[pid], seed=3000 + pid)
            use_gpu = (pid < 2)  # Peers 0,1 = GPU; Peers 2,3 = CPU-only!
            sh = GoldwaveLocalShard(pf, m_p, w_p, r_p, qd=32, use_cuda=use_gpu, shard_id=pid)
            shards_to_close.append(sh)
            peer_shards.append(sh)
            srv = GoldwavePeerServer(sh, host="127.0.0.1", port=0)
            servers_to_close.append(srv)
            peer_servers.append(srv)
            # Compute exact dense reference per shard to construct exact 1.50 GiB ground truth!
            q_s = q.to(sh.device, dtype=torch.float32) * (1.0 / math.sqrt(HEAD_DIM))
            o_ref, m_ref, l_ref, _ = sh._eval_pages_online(q_s, list(range(pages_per_peer)))
            peer_refs.append((o_ref.cpu(), m_ref.cpu(), l_ref.cpu()))

        from fabric_node import online_softmax_merge
        truth_out, _, _ = online_softmax_merge(peer_refs)
        endpoints = [(s.host, s.port) for s in peer_servers]
        coord = GoldwaveCoordinator(endpoints)

        try:
            for mode in ("certified", "sketch"):
                _ = coord.query_network(q, mode=mode, eps=1e-3, margin=6.5, n_seeds=4)  # warmup
                ms_runs = []
                for _ in range(5):
                    net_out, nst = coord.query_network(q, mode=mode, eps=1e-3, margin=6.5, n_seeds=4)
                    ms_runs.append(nst["ms"])
                avg_ms = sum(ms_runs) / len(ms_runs)
                err_net = (net_out - truth_out).abs().max().item()
                raw_net_bytes = n_peers * pages_per_peer * PAGE_BYTES  # 1.61 GB
                wire_ratio = raw_net_bytes / nst["wire_bytes"]
                # Projected wire time on Colin's actual 1.2 Gbps Wi-Fi (~100 MB/s + 2 ms LAN RTT x 2)
                wifi_naive_s = raw_net_bytes / 100e6
                wifi_gw_ms = avg_ms + 4.0 + (nst["wire_bytes"] / 100e6) * 1000.0
                print(f"  [4-Node TCP {mode:<9}] {avg_ms:6.2f} ms (loopback) | "
                      f"Wire={nst['wire_bytes']:,} B vs {raw_net_bytes/1e9:.2f} GB ({wire_ratio:,.0f}x less!) | "
                      f"NVMe={nst['nvme_bytes']/1e6:5.2f} MB (pruned {nst['pruned_pct']:5.2f}%, {nst['peers_skipped']}/{nst['peers_total']} peers skipped!) | "
                      f"err={err_net:.2e}")
                print(f"      -> On 1.2 Gbps Wi-Fi LAN: Naive remote transfer = {wifi_naive_s:5.1f} s  vs  Goldwave-Fabric = {wifi_gw_ms:5.1f} ms ({wifi_naive_s*1000/wifi_gw_ms:,.0f}x faster!)")
        finally:
            coord.close()

    finally:
        for srv in servers_to_close:
            srv.close()
        for sh in shards_to_close:
            sh.close()
        for fp in files_to_clean:
            if os.path.exists(fp):
                try:
                    os.remove(fp)
                except OSError:
                    pass
        print("\nCleaned up all temporary NVMe store files cleanly.")


if __name__ == "__main__":
    main()
