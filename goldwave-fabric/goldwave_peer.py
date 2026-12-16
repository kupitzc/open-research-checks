"""
Goldwave-Fabric Secure Peer Launcher (LAN / Tailscale / WAN Ready)
==================================================================
One-command runner to expose a local NVMe/cold superblock shard as an authenticated
Goldwave mesh peer (HMAC-SHA256 challenge-response + optional TLS + optional UDP LAN beacon).

Examples:
  # Run a quick authenticated loopback demo peer (auto-cleans temp shard):
  python goldwave_peer.py --demo

  # Serve an existing aligned 64 KB shard over Tailscale / LAN with shared secret auth:
  python goldwave_peer.py --store shard.bin --meta shard_meta.pt --host 0.0.0.0 --port 49160 \
      --auth-token "$GOLDWAVE_AUTH_TOKEN" --policy auto --beacon
"""
from __future__ import annotations

import argparse
import os
import ssl
import sys
import time
import torch

THIS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS_DIR)

from fabric_node import (
    GoldwaveLocalShard,
    GoldwavePeerServer,
    GoldwaveCoordinator,
    HEAD_DIM,
)


def _build_ssl_ctx(cert: str | None, key: str | None) -> ssl.SSLContext | None:
    if not cert or not key:
        return None
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(certfile=cert, keyfile=key)
    return ctx


def run_demo():
    from bench_fabric import build_nvme_store

    tmp = os.path.join(THIS_DIR, "_tmp_peer_demo.bin")
    sh = srv = coord_ok = coord_bad = None
    try:
        q = torch.randn((4, HEAD_DIM), dtype=torch.float16)
        mu, w, r, _, _ = build_nvme_store(tmp, 128, "coherent", q, [10, 11], seed=777)
        sh = GoldwaveLocalShard(tmp, mu, w, r, qd=32, device_policy="cpu", shard_id=0)
        token = "demo-goldwave-secret-key"
        srv = GoldwavePeerServer(sh, host="127.0.0.1", port=0, auth_token=token, node_name="demo-secure-peer")

        coord_ok = GoldwaveCoordinator([(srv.host, srv.port)], peer_timeout_s=1.0, auth_token=token)
        out, st = coord_ok.query_network(q, mode="certified", eps=1e-3, n_seeds=4)
        assert st["peers_healthy"] == 1
        print(f"PASS authenticated peer query ({st['ms']:.2f} ms, wire={st['wire_bytes']} B, pruned={st['pruned_pct']:.1f}%)")

        coord_bad = GoldwaveCoordinator([(srv.host, srv.port)], peer_timeout_s=0.5, auth_token="wrong-token")
        assert coord_bad.conns[0] is None
        print("PASS unauthorized peer rejected cleanly (HMAC challenge-response enforced)")
    finally:
        for obj in (coord_ok, coord_bad, srv, sh):
            if obj is not None:
                obj.close()
        if os.path.exists(tmp):
            os.remove(tmp)


def main():
    ap = argparse.ArgumentParser(description="Goldwave-Fabric Secure Peer Node Launcher")
    ap.add_argument("--demo", action="store_true", help="Run self-contained HMAC auth demo and exit")
    ap.add_argument("--store", default="", help="Path to aligned 64 KB NVMe shard file")
    ap.add_argument("--meta", default="", help="Path to .pt dict containing mu, w, r (and optional valid_counts)")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=49160)
    ap.add_argument("--policy", choices=("auto", "cpu", "gpu"), default="auto")
    ap.add_argument("--auth-token", default=os.environ.get("GOLDWAVE_AUTH_TOKEN", ""))
    ap.add_argument("--tls-cert", default="")
    ap.add_argument("--tls-key", default="")
    ap.add_argument("--beacon", action="store_true", help="Enable UDP LAN discovery beacon")
    ap.add_argument("--name", default="")
    args = ap.parse_args()

    if args.demo or not args.store:
        run_demo()
        return

    meta = torch.load(args.meta, map_location="cpu", weights_only=True)
    sh = GoldwaveLocalShard(
        args.store, meta["mu"], meta["w"], meta["r"],
        valid_counts=meta.get("valid_counts"),
        device_policy=args.policy,
    )
    ssl_ctx = _build_ssl_ctx(args.tls_cert or None, args.tls_key or None)
    srv = GoldwavePeerServer(
        sh, host=args.host, port=args.port, enable_beacon=args.beacon,
        node_name=args.name or None,
        auth_token=args.auth_token or None,
        ssl_context=ssl_ctx,
    )
    print(f"Goldwave Secure Peer `{srv.node_name}` listening on {srv.host}:{srv.port} "
          f"(policy={sh.device_policy}, auth={'HMAC' if args.auth_token else 'none'}, tls={'on' if ssl_ctx else 'off'})")
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        srv.close()
        sh.close()


if __name__ == "__main__":
    main()
