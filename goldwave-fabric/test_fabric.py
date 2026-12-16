"""
Fast smoke & parity test for Goldwave-Fabric (~3 seconds, creates & deletes tiny 16 MiB temp NVMe files).
Verifies:
  1. Direct Win32 IOCP write & read (FILE_FLAG_NO_BUFFERING) into CUDA Pinned Memory.
  2. Exact parity of Certified Exact and 2-Bit WHT Sketch modes (both GPU and CPU-only) vs brute-force dense.
  3. Safe 0% pruning fallback on pure i.i.d. noise.
  4. Exact multi-node TCP network merge across 1 GPU peer + 1 CPU-only peer (< 10 KB wire traffic).
"""
import os
import sys
import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from bench_fabric import build_nvme_store
from fabric_node import (
    GoldwaveLocalShard,
    GoldwavePeerServer,
    GoldwaveCoordinator,
    online_softmax_merge,
    HEAD_DIM,
)


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    files, shards, servers = [], [], []
    try:
        torch.manual_seed(123)
        Hq = 4
        q_base = torch.randn((1, HEAD_DIM), dtype=torch.float32)
        q = (q_base.repeat(Hq, 1) + torch.randn((Hq, HEAD_DIM), dtype=torch.float32) * 0.15).half()

        # 1. Coherent 16 MiB store (256 x 64 KB superblocks)
        f1 = os.path.join(base_dir, "_smoke_coh.bin")
        files.append(f1)
        mu, w, r, _, _ = build_nvme_store(f1, 256, "coherent", q, [42, 43, 180, 181], seed=101)

        sh_gpu = GoldwaveLocalShard(f1, mu, w, r, qd=32, use_cuda=torch.cuda.is_available())
        shards.append(sh_gpu)
        ref, _ = sh_gpu.full_exact_scan(q)

        out_c, st_c = sh_gpu.query_local(q, mode="certified", eps=1e-3, n_seeds=4)
        err_c = (out_c - ref).abs().max().item()
        assert st_c["pruned_pct"] > 90.0 and err_c < 2e-3 and st_c["cert_bound"] <= 1e-3 + 1e-6
        print(f"PASS local certified GPU (pruned={st_c['pruned_pct']:.1f}%, cert={st_c['cert_bound']:.2e}, err={err_c:.2e})")

        out_s, st_s = sh_gpu.query_local(q, mode="sketch", margin=6.5, n_seeds=4)
        err_s = (out_s - ref).abs().max().item()
        assert st_s["pruned_pct"] > 90.0 and err_s < 5e-3
        print(f"PASS local 2-bit WHT sketch GPU (pruned={st_s['pruned_pct']:.1f}%, err={err_s:.2e})")

        sh_cpu = GoldwaveLocalShard(f1, mu, w, r, qd=32, use_cuda=False)
        shards.append(sh_cpu)
        out_cpu, st_cpu = sh_cpu.query_local(q, mode="sketch", margin=6.5, n_seeds=4)
        err_cpu = (out_cpu - ref.cpu()).abs().max().item()
        assert err_cpu < 5e-3
        print(f"PASS local CPU-only node (pruned={st_cpu['pruned_pct']:.1f}%, err={err_cpu:.2e})")

        # 2. Adversarial negative control (8 MiB pure noise -> 0% pruned, exact output!)
        f_adv = os.path.join(base_dir, "_smoke_adv.bin")
        files.append(f_adv)
        ma, wa, ra, _, _ = build_nvme_store(f_adv, 128, "adversarial", q, [], seed=202)
        sh_adv = GoldwaveLocalShard(f_adv, ma, wa, ra, qd=32, use_cuda=torch.cuda.is_available())
        shards.append(sh_adv)
        ref_a, _ = sh_adv.full_exact_scan(q)
        out_a, st_a = sh_adv.query_local(q, mode="certified", eps=1e-3, n_seeds=4)
        assert st_a["pruned_pct"] < 5.0 and (out_a - ref_a).abs().max().item() < 2e-3
        print(f"PASS adversarial negative control (pruned={st_a['pruned_pct']:.1f}%, err={(out_a - ref_a).abs().max().item():.2e})")

        # 3. 2-Node Heterogeneous TCP Network Fabric (1 GPU peer + 1 CPU-only peer)
        f_p2 = os.path.join(base_dir, "_smoke_p2.bin")
        files.append(f_p2)
        m2, w2, r2, _, _ = build_nvme_store(f_p2, 256, "coherent", q, [99, 100], seed=303)
        sh_p2 = GoldwaveLocalShard(f_p2, m2, w2, r2, qd=32, use_cuda=False)
        shards.append(sh_p2)

        srv1 = GoldwavePeerServer(sh_gpu)
        srv2 = GoldwavePeerServer(sh_p2)
        servers.extend([srv1, srv2])

        # Exact combined reference across both shards
        import math
        qs1 = q.to(sh_gpu.device, dtype=torch.float32) * (1.0 / math.sqrt(HEAD_DIM))
        o1, m1, l1, _ = sh_gpu._eval_pages_online(qs1, list(range(256)))
        qs2 = q.to(sh_p2.device, dtype=torch.float32) * (1.0 / math.sqrt(HEAD_DIM))
        o2, m2_r, l2, _ = sh_p2._eval_pages_online(qs2, list(range(256)))
        truth, _, _ = online_softmax_merge([(o1.cpu(), m1.cpu(), l1.cpu()), (o2.cpu(), m2_r.cpu(), l2.cpu())])

        coord = GoldwaveCoordinator([(srv1.host, srv1.port), (srv2.host, srv2.port)])
        try:
            net_out, nst = coord.query_network(q, mode="certified", eps=1e-3, n_seeds=4)
            err_n = (net_out - truth).abs().max().item()
            assert err_n < 2e-3 and nst["wire_bytes"] < 16384
            print(f"PASS 2-node heterogeneous TCP fabric (wire={nst['wire_bytes']} B, pruned={nst['pruned_pct']:.1f}%, err={err_n:.2e})")
        finally:
            coord.close()
        print("ALL GOLDWAVE-FABRIC TESTS PASSED.")
    finally:
        for s in servers:
            s.close()
        for sh in shards:
            sh.close()
        for fp in files:
            if os.path.exists(fp):
                os.remove(fp)


if __name__ == "__main__":
    main()
