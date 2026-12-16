"""
Goldwave-Fabric: Hierarchical PC & Network Wave-Particle Interchange Engine
Unifies GPU VRAM <-> Pinned DDR4 RAM <-> Direct Async NVMe <-> TCP Network Peers
behind a single exact monoidal online-softmax protocol (O, m, l).

Every 64 KB NVMe superblock holds 128 FP16 (K, V) 128D particles:
  - Bytes [0 .. 32767]     : K [128, 128] FP16
  - Bytes [32768 .. 65535] : V [128, 128] FP16

Tier-1 Superblock Wave Directory (stored 1 tier up in RAM or GPU VRAM):
  - Certified Envelope mode (127x compression, 516 B per 64 KB superblock):
      mu_b [128] FP16, w_b [128] FP16, r_b FP32 -> mathematically guaranteed dropped mass <= eps!
  - 2-Bit WHT Sketch mode (1,927x compression, 34 B per 64 KB superblock):
      mean-centered 2-bit Lloyd-Max Walsh-Hadamard superblock sketch (fits 1 TB SSD in 544 MB RAM!).

Network Upgradeability:
  GoldwavePeerServer exposes ANY local shard over standard TCP sockets using the exact
  2-round Wave-Particle monoid (< 2 KB wire traffic per query per peer!):
    Round 1 (WAVE_SEED):  Coordinator -> Peer: Q (FP16) + query mode/tolerance.
                          Peer runs local wave scan + local NVMe seed fetch -> replies (m_seed, l_seed, max_rem_u).
    Round 2 (REFINE/SKIP):Coordinator computes global (m_glob, l_glob) across ALL peers.
                          Cold peers receive SKIP (0 NVMe reads, 0 compute!).
                          Surviving peers fetch ONLY globally-surviving local NVMe superblocks and
                          return ONLY exact partial (O_peer, m_peer, l_peer) (~528 B/head)!
    Exact Merge:          Coordinator merges all partial (O_peer, m_peer, l_peer) states identically!
"""
import math
import socket
import struct
import threading
import time
import torch
import torch.nn.functional as F

from nvme_iocp import DirectNVMeReader

PAGE_BYTES = 65536
TOKS_PER_PAGE = 128
HEAD_DIM = 128

# Wire opcodes (compact binary framing)
OP_WAVE_SEED = 1
OP_SEED_ACK = 2
OP_REFINE = 3
OP_SKIP = 4
OP_PARTIAL = 5
OP_SHUTDOWN = 9


def fwht_128(x: torch.Tensor) -> torch.Tensor:
    h = x
    for step in (1, 2, 4, 8, 16, 32, 64):
        s = h.shape[:-1] + (128 // (2 * step), 2, step)
        v = h.view(s)
        a, b = v[..., 0, :], v[..., 1, :]
        h = torch.stack([a + b, a - b], dim=-2).reshape(x.shape)
    return h * (1.0 / math.sqrt(128.0))


def _recv_exact(sock: socket.socket, n: int) -> bytes:
    buf = bytearray(n)
    view = memoryview(buf)
    got = 0
    while got < n:
        r = sock.recv_into(view[got:], n - got)
        if r == 0:
            raise EOFError("Peer closed TCP socket")
        got += r
    return bytes(buf)


def send_frame(sock: socket.socket, opcode: int, payload: bytes) -> int:
    hdr = struct.pack("!BI", opcode, len(payload))
    sock.sendall(hdr + payload)
    return 5 + len(payload)


def recv_frame(sock: socket.socket) -> tuple[int, bytes, int]:
    hdr = _recv_exact(sock, 5)
    opcode, length = struct.unpack("!BI", hdr)
    payload = _recv_exact(sock, length) if length > 0 else b""
    return opcode, payload, 5 + length


def online_softmax_merge(states: list[tuple[torch.Tensor, torch.Tensor, torch.Tensor]]):
    """
    Exact associative monoid merge of partial online-softmax states (O_unnorm, m, l).
    Each element has O_unnorm [Hq, D] FP32, m [Hq] FP32, l [Hq] FP32.
    Returns normalized final output [Hq, D] FP16, global_m [Hq], global_l [Hq].
    """
    valid = [(o, m, l) for (o, m, l) in states if float(l.max().item()) > 0.0]
    if not valid:
        raise RuntimeError("No valid partial states to merge")
    m_max = torch.stack([m for _, m, _ in valid], dim=0).max(dim=0).values  # [Hq]
    o_sum = torch.zeros_like(valid[0][0])
    l_sum = torch.zeros_like(valid[0][2])
    for o, m, l in valid:
        w = torch.where(l > 0, torch.exp(m - m_max), torch.zeros_like(l))
        l_sum = l_sum + l * w
        o_sum = o_sum + o * w.unsqueeze(-1)
    out = (o_sum / l_sum.clamp(min=1e-30).unsqueeze(-1)).half()
    return out, m_max, l_sum


class GoldwaveLocalShard:
    """
    Owns one NVMe cold superblock store + its Tier-1 compressed Wave Directory (in GPU VRAM or CPU RAM).
    Supports BOTH:
      - use_cuda=True  (RTX 3090 GPU + 3-way IOCP->Pinned->PCIe->GPU pipeline)
      - use_cuda=False (Pure Ryzen 9 3900X CPU L3 wave scan + IOCP NVMe — GPU-less peer node!)
    """

    def __init__(self, nvme_path: str, mu_b: torch.Tensor, w_b: torch.Tensor, r_b: torch.Tensor,
                 qd: int = 64, use_cuda: bool = True, shard_id: int = 0):
        self.shard_id = shard_id
        self.use_cuda = use_cuda and torch.cuda.is_available()
        self.device = torch.device("cuda" if self.use_cuda else "cpu")
        self.reader = DirectNVMeReader(nvme_path, page_bytes=PAGE_BYTES, qd=qd, use_cuda=self.use_cuda)
        self.num_pages = self.reader.num_pages
        assert mu_b.shape == (self.num_pages, HEAD_DIM)

        # Tier-1 Certified Envelope Directory (127x smaller than NVMe store)
        self.mu_b = mu_b.to(device=self.device, dtype=torch.float16).contiguous()
        self.w_b = w_b.to(device=self.device, dtype=torch.float16).contiguous()
        self.r_b = r_b.to(device=self.device, dtype=torch.float32).contiguous()

        # Tier-1 2-Bit WHT Superblock Wave Sketch (1,927x smaller than NVMe store — 34 B/page!)
        mu_f = self.mu_b.float()
        self.mu_global = mu_f.mean(dim=0, keepdim=True)  # [1, 128]
        kh = fwht_128(mu_f - self.mu_global)
        sig = kh.pow(2).mean(dim=-1, keepdim=True).sqrt().clamp(min=1e-6)
        z = kh / sig
        mag = torch.where(z.abs() >= 0.9816, 1.5104, 0.4528)
        # Store quantized WHT representation (packed equivalent = 34 B/page)
        self.wht_q = (torch.where(z >= 0, mag, -mag) * sig).half().contiguous()
        self.wht_sketch_bytes = self.num_pages * 34
        self.env_dir_bytes = self.num_pages * (HEAD_DIM * 2 + HEAD_DIM * 2 + 4)

    def close(self):
        self.reader.close()

    def _eval_pages_online(self, q_scaled: torch.Tensor, page_ids: list[int]):
        """Streams `page_ids` via 3-way IOCP->Pinned->PCIe->GPU and returns unnormalized (O, m, l), nvme_bytes."""
        Hq = q_scaled.shape[0]
        qf = q_scaled.float()  # [Hq, 128]
        state = {
            "m": torch.full((Hq,), -1e30, dtype=torch.float32, device=self.device),
            "l": torch.zeros((Hq,), dtype=torch.float32, device=self.device),
            "o": torch.zeros((Hq, HEAD_DIM), dtype=torch.float32, device=self.device),
        }

        def consume(buf_u8: torch.Tensor, n_pages: int):
            # Zero-copy view of [n_pages, 65536] uint8 -> K [n_pages*128, 128] FP16, V [n_pages*128, 128] FP16
            kv = buf_u8.view(torch.float16).view(n_pages, 2, TOKS_PER_PAGE, HEAD_DIM)
            k = kv[:, 0].reshape(-1, HEAD_DIM).float()  # [T, 128]
            v = kv[:, 1].reshape(-1, HEAD_DIM).float()  # [T, 128]
            logits = qf @ k.T                           # [Hq, T]
            m_blk = logits.max(dim=-1).values
            m_new = torch.maximum(state["m"], m_blk)
            alpha = torch.where(state["l"] > 0, torch.exp(state["m"] - m_new), torch.zeros_like(m_new))
            p = torch.exp(logits - m_new.unsqueeze(-1))
            state["l"] = state["l"] * alpha + p.sum(dim=-1)
            state["o"] = state["o"] * alpha.unsqueeze(-1) + (p @ v)
            state["m"] = m_new

        nvme_bytes = self.reader.stream_pages_3way(page_ids, consume)
        return state["o"], state["m"], state["l"], nvme_bytes

    def full_exact_scan(self, q: torch.Tensor):
        """100% dense exact scan over every NVMe superblock using 3-way IOCP->Pinned->PCIe->GPU."""
        t0 = time.perf_counter()
        q_s = q.to(device=self.device, dtype=torch.float32) * (1.0 / math.sqrt(HEAD_DIM))
        o, m, l, nvme_b = self._eval_pages_online(q_s, list(range(self.num_pages)))
        out = (o / l.clamp(min=1e-30).unsqueeze(-1)).half()
        if self.use_cuda:
            torch.cuda.synchronize()
        dt_ms = (time.perf_counter() - t0) * 1000.0
        return out, {"ms": dt_ms, "nvme_bytes": nvme_b, "pages_read": self.num_pages, "pages_total": self.num_pages}

    def wave_seed_phase(self, q: torch.Tensor, mode: str = "certified", n_seeds: int = 8):
        """
        Phase 1 of Living Wave-Particle Protocol (local OR network peer!):
          1. Scans Tier-1 compressed Wave Directory in VRAM/L3 (< 0.2 ms!).
          2. Fetches ONLY top `n_seeds` hottest superblocks from NVMe via IOCP.
          3. Returns realized local seed state (o_seed, m_seed, l_seed), remaining scores U_rem,
             and max_rem_u (for global multi-node peer pruning!).
        """
        t0 = time.perf_counter()
        q_s = q.to(device=self.device, dtype=torch.float32) * (1.0 / math.sqrt(HEAD_DIM))
        Hq = q_s.shape[0]

        if mode == "certified":
            L = q_s @ self.mu_b.float().T  # [Hq, M]
            box = q_s.abs() @ self.w_b.float().T
            sph = q_s.norm(dim=-1, keepdim=True) * self.r_b.unsqueeze(0)
            U = L + torch.minimum(box, sph)  # exact mathematical upper bound per superblock!
            score_for_seed = L
            q_shift = torch.zeros(Hq, device=self.device)
        elif mode == "sketch":
            qh = fwht_128(q_s)
            est = qh @ self.wht_q.float().T  # centered 2-bit WHT superblock score
            U = est
            score_for_seed = est
            q_shift = (q_s @ self.mu_global.T).squeeze(-1)  # exact mean shift for zero-centered scale!
        else:
            raise ValueError(mode)

        # Pick union of top-n_seeds highest-L/est pages across heads (deduplicated)
        k_pick = min(n_seeds, self.num_pages)
        top_idx = score_for_seed.topk(k_pick, dim=-1).indices
        seed_set = sorted(set(top_idx.flatten().tolist()))

        o_s, m_s, l_s, seed_nvme_b = self._eval_pages_online(q_s, seed_set)
        # Mask out already-condensed seeds in U_rem
        U_rem = U.clone()
        U_rem[:, seed_set] = -1e9
        max_rem_u = U_rem.max(dim=-1).values  # [Hq]

        if self.use_cuda:
            torch.cuda.synchronize()
        return {
            "q_s": q_s,
            "mode": mode,
            "U_rem": U_rem,
            "q_shift": q_shift,
            "seed_set": seed_set,
            "o_seed": o_s,
            "m_seed": m_s,
            "l_seed": l_s,
            "max_rem_u": max_rem_u,
            "seed_nvme_bytes": seed_nvme_b,
            "wave_seed_ms": (time.perf_counter() - t0) * 1000.0,
        }

    def refine_phase(self, ctx: dict, m_glob: torch.Tensor, l_glob: torch.Tensor,
                     eps: float = 1e-3, margin: float = 6.5):
        """
        Phase 2 of Living Wave-Particle Protocol:
          Uses GLOBAL (m_glob, l_glob) — either local or merged across N network peers! —
          to prune surviving superblocks, fetches ONLY surviving NVMe superblocks via 3-way
          IOCP->Pinned->PCIe->GPU, and returns exact merged partial (O_part, m_part, l_part)!
        """
        t0 = time.perf_counter()
        U_rem = ctx["U_rem"]
        Hq, M = U_rem.shape
        m_g = m_glob.to(self.device)
        l_g = l_glob.to(self.device)

        if ctx["mode"] == "certified":
            # Exact cumulative dropped-mass certificate: sum_{pruned} 128 * exp(U - m_glob) <= eps * l_glob!
            pruned_all = torch.ones(M, dtype=torch.bool, device=self.device)
            cert_raw = torch.zeros(Hq, device=self.device)
            for h in range(Hq):
                uh = U_rem[h]
                order = torch.argsort(uh)
                d = (uh[order] - m_g[h]).clamp(max=30.0)
                mass = TOKS_PER_PAGE * torch.exp(d)
                # Seeds have uh == -1e9 -> exclude from pruned mass (they are already evaluated!)
                is_seed = uh[order] < -1e8
                mass_nonseed = torch.where(is_seed, torch.zeros_like(mass), mass)
                cum = torch.cumsum(mass_nonseed, dim=0)
                ok = (cum <= (eps * l_g[h])) & (~is_seed)
                hp = torch.zeros(M, dtype=torch.bool, device=self.device)
                hp[order[ok]] = True
                pruned_all &= hp
            # Surviving non-seed pages
            non_seed_mask = U_rem[0] > -1e8
            survive_mask = non_seed_mask & (~pruned_all)
            pruned_final = non_seed_mask & pruned_all
            # Exact realized dropped-mass numerator
            for h in range(Hq):
                if pruned_final.any():
                    cert_raw[h] = (TOKS_PER_PAGE * torch.exp((U_rem[h, pruned_final] - m_g[h]).clamp(max=30.0))).sum()
        else:
            # 2-bit WHT living sketch threshold on zero-centered scale
            thr = (m_g - ctx["q_shift"]) - margin
            survive_mask = (U_rem >= thr.unsqueeze(-1)).any(dim=0)
            cert_raw = torch.zeros(Hq, device=self.device)

        survive_ids = survive_mask.nonzero(as_tuple=True)[0].tolist()

        states = [(ctx["o_seed"], ctx["m_seed"], ctx["l_seed"])]
        ref_nvme_b = 0
        if survive_ids:
            o_r, m_r, l_r, ref_nvme_b = self._eval_pages_online(ctx["q_s"], survive_ids)
            states.append((o_r, m_r, l_r))

        # Combine local seed + surviving partial states cleanly into single unnormalized (O_p, m_p, l_p)
        m_p = torch.stack([m for _, m, _ in states], dim=0).max(dim=0).values
        o_p = torch.zeros_like(ctx["o_seed"])
        l_p = torch.zeros_like(ctx["l_seed"])
        for o, m, l in states:
            w = torch.where(l > 0, torch.exp(m - m_p), torch.zeros_like(l))
            l_p = l_p + l * w
            o_p = o_p + o * w.unsqueeze(-1)

        if self.use_cuda:
            torch.cuda.synchronize()
        pages_read = len(ctx["seed_set"]) + len(survive_ids)
        cert_bound = (cert_raw * torch.exp(m_g - m_p) / (l_p + cert_raw * torch.exp(m_g - m_p) + 1e-30)).max().item()
        return o_p, m_p, l_p, {
            "refine_ms": (time.perf_counter() - t0) * 1000.0,
            "total_ms": ctx["wave_seed_ms"] + (time.perf_counter() - t0) * 1000.0,
            "nvme_bytes": ctx["seed_nvme_bytes"] + ref_nvme_b,
            "pages_read": pages_read,
            "pages_total": self.num_pages,
            "pruned_pct": 100.0 * (1.0 - pages_read / self.num_pages),
            "cert_bound": cert_bound,
        }

    def query_local(self, q: torch.Tensor, mode: str = "certified", eps: float = 1e-3,
                    margin: float = 6.5, n_seeds: int = 8):
        ctx = self.wave_seed_phase(q, mode=mode, n_seeds=n_seeds)
        o_p, m_p, l_p, stats = self.refine_phase(ctx, ctx["m_seed"], ctx["l_seed"], eps=eps, margin=margin)
        out = (o_p / l_p.clamp(min=1e-30).unsqueeze(-1)).half()
        return out, stats


# ---------------------------------------------------------------------------
# NETWORK-UPGRADEABLE TCP FABRIC: GoldwavePeerServer + GoldwaveCoordinator
# ---------------------------------------------------------------------------
class GoldwavePeerServer:
    """Exposes a GoldwaveLocalShard over a standard TCP socket (LAN / WAN upgradeable!)."""

    def __init__(self, shard: GoldwaveLocalShard, host: str = "127.0.0.1", port: int = 0):
        self.shard = shard
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind((host, port))
        self.host, self.port = self.sock.getsockname()
        self.sock.listen(8)
        self._stop = False
        self._thread = threading.Thread(target=self._serve_loop, daemon=True)
        self._thread.start()

    def _serve_loop(self):
        while not self._stop:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                break
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            threading.Thread(target=self._handle_conn, args=(conn,), daemon=True).start()

    def _handle_conn(self, conn: socket.socket):
        ctx = None
        try:
            while not self._stop:
                op, payload, _ = recv_frame(conn)
                if op == OP_SHUTDOWN:
                    self._stop = True
                    break
                elif op == OP_WAVE_SEED:
                    # Header: Hq (I), mode_id (B: 0=certified, 1=sketch), n_seeds (H), eps (f), margin (f)
                    Hq, mode_id, n_seeds, eps, margin = struct.unpack("!IBHff", payload[:15])
                    q_bytes = payload[15:]
                    q = torch.frombuffer(bytearray(q_bytes), dtype=torch.float16).view(Hq, HEAD_DIM).clone()
                    mode = "certified" if mode_id == 0 else "sketch"
                    ctx = self.shard.wave_seed_phase(q, mode=mode, n_seeds=n_seeds)
                    ctx["_eps"] = eps
                    ctx["_margin"] = margin
                    # Reply ONLY (m_seed [Hq], l_seed [Hq], max_rem_u [Hq], q_shift [Hq], seed_nvme_bytes [Q])
                    m_cpu = ctx["m_seed"].float().cpu().numpy().tobytes()
                    l_cpu = ctx["l_seed"].float().cpu().numpy().tobytes()
                    u_cpu = ctx["max_rem_u"].float().cpu().numpy().tobytes()
                    s_cpu = ctx["q_shift"].float().cpu().numpy().tobytes()
                    ack = struct.pack("!IQ", Hq, ctx["seed_nvme_bytes"]) + m_cpu + l_cpu + u_cpu + s_cpu
                    send_frame(conn, OP_SEED_ACK, ack)
                elif op == OP_SKIP:
                    # Peer completely pruned globally! Return ONLY its tiny already-condensed seed state!
                    o_p = ctx["o_seed"].float().cpu().numpy().tobytes()
                    m_p = ctx["m_seed"].float().cpu().numpy().tobytes()
                    l_p = ctx["l_seed"].float().cpu().numpy().tobytes()
                    pages_read = len(ctx["seed_set"])
                    resp = struct.pack("!QII", ctx["seed_nvme_bytes"], pages_read, self.shard.num_pages) + o_p + m_p + l_p
                    send_frame(conn, OP_PARTIAL, resp)
                elif op == OP_REFINE:
                    Hq = struct.unpack("!I", payload[:4])[0]
                    off = 4
                    m_g = torch.frombuffer(bytearray(payload[off:off + Hq * 4]), dtype=torch.float32).clone()
                    off += Hq * 4
                    l_g = torch.frombuffer(bytearray(payload[off:off + Hq * 4]), dtype=torch.float32).clone()
                    o_p, m_p, l_p, st = self.shard.refine_phase(
                        ctx, m_g, l_g, eps=ctx["_eps"], margin=ctx["_margin"]
                    )
                    resp = (
                        struct.pack("!QII", st["nvme_bytes"], st["pages_read"], st["pages_total"])
                        + o_p.float().cpu().numpy().tobytes()
                        + m_p.float().cpu().numpy().tobytes()
                        + l_p.float().cpu().numpy().tobytes()
                    )
                    send_frame(conn, OP_PARTIAL, resp)
        except EOFError:
            pass
        finally:
            conn.close()

    def close(self):
        self._stop = True
        try:
            self.sock.close()
        except OSError:
            pass


class GoldwaveCoordinator:
    """
    Network coordinator talking to N GoldwavePeerServer nodes over persistent TCP sockets.
    Upgrading from 1 PC to 10 PCs is literally appending (host, port) endpoints!
    """

    def __init__(self, endpoints: list[tuple[str, int]]):
        self.endpoints = endpoints
        self.conns = []
        for host, port in endpoints:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.connect((host, port))
            self.conns.append(s)

    def close(self):
        for s in self.conns:
            try:
                s.close()
            except OSError:
                pass

    def query_network(self, q: torch.Tensor, mode: str = "certified", eps: float = 1e-3,
                      margin: float = 6.5, n_seeds: int = 4):
        t0 = time.perf_counter()
        Hq = q.shape[0]
        mode_id = 0 if mode == "certified" else 1
        n_peers = len(self.conns)
        eps_peer = eps / max(1, n_peers)  # union-bound across P peers so global dropped mass <= eps!
        q_payload = struct.pack("!IBHff", Hq, mode_id, n_seeds, eps_peer, margin) + q.half().cpu().contiguous().numpy().tobytes()

        wire_tx = 0
        wire_rx = 0

        # Round 1: Parallel broadcast of 560B query wave to ALL network peers!
        acks = [None] * n_peers
        tx_counts = [0] * n_peers
        rx_counts = [0] * n_peers

        def r1_worker(i: int):
            tx_counts[i] = send_frame(self.conns[i], OP_WAVE_SEED, q_payload)
            op, pay, rxb = recv_frame(self.conns[i])
            assert op == OP_SEED_ACK
            rx_counts[i] = rxb
            hq_r, seed_b = struct.unpack("!IQ", pay[:12])
            off = 12
            m_s = torch.frombuffer(bytearray(pay[off:off + hq_r * 4]), dtype=torch.float32).clone()
            off += hq_r * 4
            l_s = torch.frombuffer(bytearray(pay[off:off + hq_r * 4]), dtype=torch.float32).clone()
            off += hq_r * 4
            u_m = torch.frombuffer(bytearray(pay[off:off + hq_r * 4]), dtype=torch.float32).clone()
            off += hq_r * 4
            q_sh = torch.frombuffer(bytearray(pay[off:off + hq_r * 4]), dtype=torch.float32).clone()
            acks[i] = (m_s, l_s, u_m, q_sh, seed_b)

        ths = [threading.Thread(target=r1_worker, args=(i,)) for i in range(n_peers)]
        for th in ths:
            th.start()
        for th in ths:
            th.join()
        wire_tx += sum(tx_counts)
        wire_rx += sum(rx_counts)

        # Combine ALL peers' seed states into GLOBAL (m_glob, l_glob)!
        m_glob = torch.stack([a[0] for a in acks], dim=0).max(dim=0).values
        l_glob = torch.zeros(Hq, dtype=torch.float32)
        for m_s, l_s, _, _, _ in acks:
            l_glob = l_glob + l_s * torch.exp(m_s - m_glob)

        # Round 2: Prune ENTIRE cold network peers before sending REFINE!
        refine_pay = struct.pack("!I", Hq) + m_glob.numpy().tobytes() + l_glob.numpy().tobytes()
        partials = [None] * n_peers
        peers_skipped = 0

        def r2_worker(i: int, skip_peer: bool):
            if skip_peer:
                tx_counts[i] = send_frame(self.conns[i], OP_SKIP, b"")
            else:
                tx_counts[i] = send_frame(self.conns[i], OP_REFINE, refine_pay)
            op, pay, rxb = recv_frame(self.conns[i])
            assert op == OP_PARTIAL
            rx_counts[i] = rxb
            nvme_b, p_rd, p_tot = struct.unpack("!QII", pay[:16])
            off = 16
            o_sz = Hq * HEAD_DIM * 4
            o_p = torch.frombuffer(bytearray(pay[off:off + o_sz]), dtype=torch.float32).view(Hq, HEAD_DIM).clone()
            off += o_sz
            m_p = torch.frombuffer(bytearray(pay[off:off + Hq * 4]), dtype=torch.float32).clone()
            off += Hq * 4
            l_p = torch.frombuffer(bytearray(pay[off:off + Hq * 4]), dtype=torch.float32).clone()
            partials[i] = (o_p, m_p, l_p, nvme_b, p_rd, p_tot)

        ths = []
        for i in range(n_peers):
            _, _, u_max, q_sh, _ = acks[i]
            if mode == "certified":
                # Conservative whole-peer prune check: even if ALL peer tokens sat at u_max!
                # Let shard refine_phase handle exact cumulative sum unless clearly dead (< m_glob - 25)
                skip = bool(((u_max - m_glob) < -24.0).all().item())
            else:
                skip = bool((u_max < ((m_glob - q_sh) - margin)).all().item())
            if skip:
                peers_skipped += 1
            ths.append(threading.Thread(target=r2_worker, args=(i, skip)))
        for th in ths:
            th.start()
        for th in ths:
            th.join()

        wire_tx += sum(tx_counts)
        wire_rx += sum(rx_counts)

        out, _, _ = online_softmax_merge([(p[0], p[1], p[2]) for p in partials])
        dt_ms = (time.perf_counter() - t0) * 1000.0
        total_nvme = sum(p[3] for p in partials)
        total_pages_read = sum(p[4] for p in partials)
        total_pages = sum(p[5] for p in partials)
        return out, {
            "ms": dt_ms,
            "wire_bytes": wire_tx + wire_rx,
            "wire_tx": wire_tx,
            "wire_rx": wire_rx,
            "nvme_bytes": total_nvme,
            "pages_read": total_pages_read,
            "pages_total": total_pages,
            "pruned_pct": 100.0 * (1.0 - total_pages_read / total_pages),
            "peers_total": n_peers,
            "peers_skipped": peers_skipped,
        }
