"""Custodian generator for R36 noise-endpoint Track A (f=0 vs f=1) and Track B (7-f ladder).

Do not deliver private/ outputs to the predictor. Refuses to overwrite existing directories.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import math
import random
import secrets
from pathlib import Path

import numpy as np
import original_generator as g
from common import (
    FITS,
    PROD_SETTINGS,
    SCHEDULE_ORDER,
    SCHEDULES,
    TRACK_A_AUDIT,
    TRACK_A_ENDPOINTS,
    TRACK_A_PUBLIC,
    TRACK_B_AUDIT,
    TRACK_B_FRACTIONS,
    TRACK_B_PUBLIC,
    compute_angles,
    dump,
    freeze,
    load,
    sha,
    write_csv,
)


def tape(master: bytes, domain: str) -> random.Random:
    digest = hashlib.sha256(master + b"\x00" + domain.encode("ascii")).digest()
    return random.Random(int.from_bytes(digest, "big"))


def draw_interior_with_times(
    fracs: tuple[float, ...],
    start: float,
    W: float,
    t0: float,
    tend: float,
    st: float,
    sy: float,
    label: str,
    T: float,
    gain: float,
    offset: float,
    rng: random.Random,
) -> tuple[list[float], list[float], int]:
    """Identical draw order to original_generator.draw_interior, returning (times, vals, redraws)."""
    redraws = 0
    while True:
        ts = [start + fr * W + rng.gauss(0.0, st) for fr in fracs]
        if t0 < ts[0] and all(x < y for x, y in itertools.pairwise(ts)) and ts[-1] < tend:
            break
        redraws += 1
    vals = [g.observe(label, t, T, gain, offset, sy, rng) for t in ts]
    return ts, vals, redraws


def _draw_latent(rng: random.Random) -> tuple[float, float, float, float]:
    T = math.exp(rng.uniform(math.log(0.7), math.log(1.4)))
    gain = math.exp(rng.uniform(math.log(0.8), math.log(1.25)))
    offset = rng.uniform(-2.0, 2.0)
    start = rng.uniform(0.2, 1.2)
    return T, gain, offset, start


def _sample_four_schedules(
    master: bytes,
    base_domain: str,
    label: str,
    T: float,
    gain: float,
    offset: float,
    start: float,
    W: float,
    st: float,
    sy: float,
) -> tuple[float, float, float, float, list[float], int, list[int]]:
    """Shared endpoints (a, e) across schedules + strictly independent per-schedule interior streams."""
    ends = tape(master, f"{base_domain}/endpoints")
    er = 0
    while True:
        t0 = start + ends.gauss(0.0, st)
        te = start + W + ends.gauss(0.0, st)
        if 0.0 <= t0 < te:
            break
        er += 1
    a = g.observe(label, t0, T, gain, offset, sy, ends)
    e = g.observe(label, te, T, gain, offset, sy, ends)

    sched_flat: list[float] = []
    redraws: list[int] = []
    for sched in SCHEDULE_ORDER:
        int_rng = tape(master, f"{base_domain}/interior/{sched}")
        ts, vals, rd = draw_interior_with_times(
            SCHEDULES[sched], start, W, t0, te, st, sy, label, T, gain, offset, int_rng
        )
        sched_flat.extend([ts[0], ts[1], vals[0], vals[1]])
        redraws.append(rd)
    return t0, te, a, e, sched_flat, er, redraws


def _build_features_from_raw(raw_rows: list[list], include_cross: bool) -> np.ndarray:
    """Vectorized angle construction from raw (a, b, c, e) columns in audit payload."""
    # Indices in raw payload (without public id):
    # Track A: latent(0)..start(9), t0(10), tend(11), a(12), e(13), then 4x(t1,t2,b,c)
    # Track B: latent(0)..start(8), t0(9), tend(10), a(11), e(12), then 4x(t1,t2,b,c)
    base_idx = 12 if include_cross else 11
    a = np.array([r[base_idx] for r in raw_rows], dtype=float)
    e = np.array([r[base_idx + 1] for r in raw_rows], dtype=float)
    cols: list[np.ndarray] = []
    for s_idx in range(len(SCHEDULE_ORDER)):
        off = base_idx + 2 + 4 * s_idx
        b = np.array([r[off + 2] for r in raw_rows], dtype=float)
        c = np.array([r[off + 3] for r in raw_rows], dtype=float)
        p1, p2, px = compute_angles(a, b, c, e)
        cols.extend([p1, p2, px] if include_cross else [p1, p2])
    return np.column_stack(cols)


def _write_shuffled_cohort(
    master: bytes,
    cohort_name: str,
    raw_rows: list[list],
    *,
    include_cross: bool,
    labeled: bool,
    shared: Path,
    private: Path,
) -> tuple[str, str]:
    feats = _build_features_from_raw(raw_rows, include_cross=include_cross)
    h_idx = 1
    lbl_idx = 4
    items: list[tuple[list, list]] = []
    for i, raw in enumerate(raw_rows):
        pub_payload = [raw[h_idx], *feats[i].tolist()]
        if labeled:
            pub_payload.append(raw[lbl_idx])
        items.append((pub_payload, raw))

    shuffle = tape(master, f"{cohort_name}/row-shuffle")
    shuffle.shuffle(items)

    def pub_iter():
        for i, (pub_row, _) in enumerate(items):
            yield [f"{cohort_name}-{i:06d}", *pub_row]

    def aud_iter():
        for i, (_, aud_row) in enumerate(items):
            yield [f"{cohort_name}-{i:06d}", *aud_row]

    pub_path = shared / f"{cohort_name}.csv.gz"
    aud_path = private / f"{cohort_name}-audit.csv.gz"
    if include_cross:
        pub_fields = TRACK_A_PUBLIC + (("label",) if labeled else ())
        aud_fields = TRACK_A_AUDIT
    else:
        pub_fields = TRACK_B_PUBLIC + (("label",) if labeled else ())
        aud_fields = TRACK_B_AUDIT
    write_csv(pub_path, pub_fields, pub_iter())
    write_csv(aud_path, aud_fields, aud_iter())
    return sha(pub_path), sha(aud_path)


def _generate_track_a_train(
    master: bytes,
    ep_name: str,
    f_val: float,
    fit_name: str,
    n_per_stratum: int,
    shared: Path,
    private: Path,
) -> tuple[str, str]:
    cohort_name = f"trackA_{ep_name}_{fit_name}"
    traj = tape(master, f"{cohort_name}/latents")
    raw_rows: list[list] = []
    n = 0
    for h, sigma, label in itertools.product(g.H, g.SIGMAS, g.CLASSES):
        W = g.WINDOW_MULT * h
        st = sigma * math.sqrt(f_val)
        sy = sigma * math.sqrt(1.0 - f_val)
        for _ in range(n_per_stratum):
            latent = f"{cohort_name}-L{n:05d}"
            n += 1
            T, gain, offset, start = _draw_latent(traj)
            t0, te, a, e, sched_flat, er, rds = _sample_four_schedules(
                master, latent, label, T, gain, offset, start, W, st, sy
            )
            raw_rows.append(
                [latent, h, sigma, f_val, label, -1, T, gain, offset, start, t0, te, a, e, *sched_flat, er, *rds]
            )
    return _write_shuffled_cohort(
        master, cohort_name, raw_rows, include_cross=True, labeled=True, shared=shared, private=private
    )


def _generate_track_a_blind(
    master: bytes,
    n_per_stratum: int,
    shared: Path,
    private: Path,
) -> dict[str, tuple[str, str]]:
    if n_per_stratum <= 0 or n_per_stratum % 2 != 0:
        raise ValueError("Track A blind n_per_stratum must be a positive even integer for exact 50/50 S2 split")
    traj = tape(master, "trackA_blind/latents")
    by_ep: dict[str, list[list]] = {ep: [] for ep, _ in TRACK_A_ENDPOINTS}
    n = 0
    for h, sigma, label in itertools.product(g.H, g.SIGMAS, g.CLASSES):
        W = g.WINDOW_MULT * h
        # Fixed outcome-blind 50/50 half-split assigned BEFORE generating any features
        split_rng = tape(master, f"trackA_blind/ks-split/{h}/{sigma}/{label}")
        halves = [0] * (n_per_stratum // 2) + [1] * (n_per_stratum // 2)
        split_rng.shuffle(halves)
        for ks_half in halves:
            latent = f"trackA_blind-L{n:05d}"
            n += 1
            T, gain, offset, start = _draw_latent(traj)
            for ep_name, f_val in TRACK_A_ENDPOINTS:
                st = sigma * math.sqrt(f_val)
                sy = sigma * math.sqrt(1.0 - f_val)
                t0, te, a, e, sched_flat, er, rds = _sample_four_schedules(
                    master, f"{latent}/{ep_name}", label, T, gain, offset, start, W, st, sy
                )
                by_ep[ep_name].append(
                    [
                        latent,
                        h,
                        sigma,
                        f_val,
                        label,
                        ks_half,
                        T,
                        gain,
                        offset,
                        start,
                        t0,
                        te,
                        a,
                        e,
                        *sched_flat,
                        er,
                        *rds,
                    ]
                )
    out: dict[str, tuple[str, str]] = {}
    for ep_name, _ in TRACK_A_ENDPOINTS:
        cohort_name = f"trackA_{ep_name}_blind"
        out[cohort_name] = _write_shuffled_cohort(
            master, cohort_name, by_ep[ep_name], include_cross=True, labeled=False, shared=shared, private=private
        )
    return out


def _generate_track_b_train(
    master: bytes,
    fit_name: str,
    n_per_stratum: int,
    shared: Path,
    private: Path,
) -> tuple[str, str]:
    cohort_name = f"trackB_{fit_name}"
    traj = tape(master, f"{cohort_name}/latents")
    raw_rows: list[list] = []
    n = 0
    for h, sigma, label in itertools.product(g.H, g.SIGMAS, g.CLASSES):
        W = g.WINDOW_MULT * h
        for _ in range(n_per_stratum):
            latent = f"{cohort_name}-L{n:05d}"
            n += 1
            f_val = traj.random()
            T, gain, offset, start = _draw_latent(traj)
            st = sigma * math.sqrt(f_val)
            sy = sigma * math.sqrt(1.0 - f_val)
            t0, te, a, e, sched_flat, er, rds = _sample_four_schedules(
                master, latent, label, T, gain, offset, start, W, st, sy
            )
            raw_rows.append(
                [latent, h, sigma, f_val, label, T, gain, offset, start, t0, te, a, e, *sched_flat, er, *rds]
            )
    return _write_shuffled_cohort(
        master, cohort_name, raw_rows, include_cross=False, labeled=True, shared=shared, private=private
    )


def _generate_track_b_blind(
    master: bytes,
    n_per_stratum: int,
    shared: Path,
    private: Path,
) -> tuple[str, str]:
    cohort_name = "trackB_blind"
    traj = tape(master, f"{cohort_name}/latents")
    raw_rows: list[list] = []
    n = 0
    for h, sigma, f_val, label in itertools.product(g.H, g.SIGMAS, TRACK_B_FRACTIONS, g.CLASSES):
        W = g.WINDOW_MULT * h
        st = sigma * math.sqrt(f_val)
        sy = sigma * math.sqrt(1.0 - f_val)
        for _ in range(n_per_stratum):
            latent = f"{cohort_name}-L{n:05d}"
            n += 1
            T, gain, offset, start = _draw_latent(traj)
            t0, te, a, e, sched_flat, er, rds = _sample_four_schedules(
                master, latent, label, T, gain, offset, start, W, st, sy
            )
            raw_rows.append(
                [latent, h, sigma, f_val, label, T, gain, offset, start, t0, te, a, e, *sched_flat, er, *rds]
            )
    return _write_shuffled_cohort(
        master, cohort_name, raw_rows, include_cross=False, labeled=False, shared=shared, private=private
    )


def generate_all(
    master: bytes,
    shared: Path,
    private: Path,
    *,
    code_digest: str,
    n_train_a: int,
    n_blind_a: int,
    n_train_b: int,
    n_blind_b: int,
    fits: tuple[str, ...],
) -> tuple[str, str]:
    if len(master) != 32:
        raise ValueError("Master seed must be exactly 32 bytes")
    if shared.resolve() == private.resolve():
        raise ValueError("Separate custody directories required")
    shared.mkdir(parents=True, exist_ok=False)
    private.mkdir(parents=True, exist_ok=False)
    dump(private / "master.json", {"master": master.hex()})

    public: dict[str, str] = {}
    audit: dict[str, str] = {}

    for ep_name, f_val in TRACK_A_ENDPOINTS:
        for fit_name in fits:
            cname = f"trackA_{ep_name}_{fit_name}"
            public[cname], audit[cname] = _generate_track_a_train(
                master, ep_name, f_val, fit_name, n_train_a, shared, private
            )

    blind_a = _generate_track_a_blind(master, n_blind_a, shared, private)
    for cname, (p_sha, a_sha) in blind_a.items():
        public[cname], audit[cname] = p_sha, a_sha

    for fit_name in fits:
        cname = f"trackB_{fit_name}"
        public[cname], audit[cname] = _generate_track_b_train(master, fit_name, n_train_b, shared, private)

    public["trackB_blind"], audit["trackB_blind"] = _generate_track_b_blind(master, n_blind_b, shared, private)

    dump(shared / "data-seal.json", public)
    dump(
        private / "custody-seal.json",
        {
            "source": code_digest,
            "public": public,
            "audit": audit,
            "master_file": sha(private / "master.json"),
        },
    )
    return sha(shared / "data-seal.json"), sha(private / "custody-seal.json")


def run(shared: Path, private: Path, master_file: Path | None) -> tuple[str, str]:
    code = freeze()
    master = bytes.fromhex(load(master_file)["master"]) if master_file else secrets.token_bytes(32)
    d_sha, c_sha = generate_all(
        master,
        shared,
        private,
        code_digest=code,
        n_train_a=PROD_SETTINGS["trackA_train_per_stratum"],
        n_blind_a=PROD_SETTINGS["trackA_blind_per_stratum"],
        n_train_b=PROD_SETTINGS["trackB_train_per_stratum"],
        n_blind_b=PROD_SETTINGS["trackB_blind_per_stratum"],
        fits=FITS,
    )
    print("shared manifest", d_sha, "custody manifest", c_sha)
    return d_sha, c_sha


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--shared", type=Path, required=True)
    ap.add_argument("--private", type=Path, required=True)
    ap.add_argument("--master-file", type=Path, default=None)
    args = ap.parse_args()
    run(args.shared, args.private, args.master_file)
