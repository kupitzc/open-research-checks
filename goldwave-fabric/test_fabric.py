"""
Fast smoke & parity test for Goldwave-Fabric v2 (~5 seconds, creates & deletes tiny 16 MiB temp NVMe files).
Verifies:
  1. Persistent sliding-window Win32 IOCP direct NVMe write & read (FILE_FLAG_NO_BUFFERING).
  2. Dynamic Auto-Tier Router (`device_policy="auto"` vs `"cpu"`), Certified Exact & 2-Bit WHT parity.
  3. Online Streaming Bucketer (`GoldwaveBucketIngestor` + `seed_spherical_centroids`) on scrambled tokens.
  4. Adversarial negative control (pure i.i.d. noise -> 0% pruned, exact output).
  5. 3-Node Heterogeneous TCP Mesh + UDP LAN Discovery Beacon + Live Mid-Session Peer-Kill Failover!
"""
import math
import os
import sys
import time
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
    TOKS_PER_PAGE,
)


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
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

        # 2. Online Streaming Bucketer on completely shuffled unsorted data (16 MiB = 32,768 tokens)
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

        # 3. Adversarial negative control (8 MiB pure noise -> 0% pruned, exact output!)
        f_adv = os.path.join(base_dir, "_smoke_adv.bin")
        files.append(f_adv)
        ma, wa, ra, _, _ = build_nvme_store(f_adv, 128, "adversarial", q, [], seed=202)
        sh_adv = GoldwaveLocalShard(f_adv, ma, wa, ra, qd=32, device_policy=pol_auto)
        shards.append(sh_adv)
        ref_a, _ = sh_adv.full_exact_scan(q)
        out_a, st_a = sh_adv.query_local(q, mode="certified", eps=1e-3, n_seeds=4)
        assert st_a["pruned_pct"] < 5.0 and (out_a - ref_a).abs().max().item() < 2e-3
        print(f"PASS adversarial negative control (pruned={st_a['pruned_pct']:.1f}%, err={(out_a - ref_a).abs().max().item():.2e})")

        # 4. 3-Node Heterogeneous TCP Mesh + UDP Discovery Beacon + Live Peer-Kill Failover!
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

        coord = GoldwaveCoordinator([(srv1.host, srv1.port), (srv2.host, srv2.port), (srv3.host, srv3.port)], peer_timeout_s=1.0)
        try:
            net3, st3 = coord.query_network(q, mode="certified", eps=1e-3, n_seeds=4)
            err3 = (net3 - truth3).abs().max().item()
            assert err3 < 2e-3 and st3["wire_bytes"] < 16384 and st3["peers_healthy"] == 3
            print(f"PASS 3-node heterogeneous TCP mesh (wire={st3['wire_bytes']} B, pruned={st3['pruned_pct']:.1f}%, err={err3:.2e})")

            # Kill peer 3 live mid-session -> must fail over cleanly to remaining 2 healthy peers!
            srv3.close()
            time.sleep(0.05)
            net2, st2 = coord.query_network(q, mode="certified", eps=1e-3, n_seeds=4)
            err2 = (net2 - truth2).abs().max().item()
            assert st2["peers_healthy"] == 2 and st2["peers_failed"] == 1 and err2 < 2e-3
            print(f"PASS live mid-session peer-kill failover (healthy=2/3, failed=1, err={err2:.2e})")
        finally:
            coord.close()

        # 5. Authenticated WAN-Ready Peer (HMAC-SHA256 challenge-response accept & reject!)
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

        # 6. Native C++ Win32 Sliding-Window IOCP + SuperblockLRU parity (if MSVC available)
        try:
            from iocp_native import load_native_iocp
            nat = load_native_iocp()
        except Exception:
            nat = None
        if nat is not None:
            rdr = nat.IOCPFileReader(os.path.abspath(f1), 65536, 32)
            try:
                raw_p = torch.empty(16 * 65536 + 4096, dtype=torch.uint8, pin_memory=has_cuda)
                off_p = (-raw_p.data_ptr()) % 4096
                aligned_p = raw_p[off_p: off_p + 16 * 65536]
                test_pids = [0, 42, 43, 180, 181, 255]
                rdr.read_pages(aligned_p.data_ptr(), 16, [(pid, i) for i, pid in enumerate(test_pids)])
                # Verify byte-for-byte match against Python IOCP DirectNVMeReader!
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
            lru = nat.SuperblockLRU(4)
            s1, r1, u1, h1 = lru.acquire([10, 20, 30])
            assert h1 == 0 and len(r1) == 3 and s1 == [0, 1, 2]
            s2, r2, u2, h2 = lru.acquire([20, 30, 40, 50])
            assert h2 == 2 and len(r2) == 2 and s2[0] == 1 and s2[1] == 2 and 0 in s2  # 10 evicted, hits protected!
            print("PASS v3 native C++ IOCPFileReader byte-exact parity + SuperblockLRU hit protection")

        print("ALL GOLDWAVE-FABRIC V3 TESTS PASSED.")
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


if __name__ == "__main__":
    main()
