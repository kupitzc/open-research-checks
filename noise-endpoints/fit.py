"""h-only grouping adapter over frozen predict.py; reads shared/ features only and seals all predictions."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import predict
from common import (
    FITS,
    FORBIDDEN_BLIND_COLUMNS,
    PROD_SETTINGS,
    TRACK_A_ARMS,
    TRACK_A_ENDPOINTS,
    TRACK_A_PUBLIC,
    TRACK_B_ARMS,
    TRACK_B_PUBLIC,
    dump,
    freeze,
    load,
    read_csv,
    sha,
    write_csv,
)

EXPECTED_H = {0.1, 0.35, 1.0}


def _check_blind_privacy(path: Path, expected_fields: tuple[str, ...]) -> None:
    if set(expected_fields) & FORBIDDEN_BLIND_COLUMNS:
        raise ValueError(f"Forbidden truth/nuisance column in schema for {path}")


def load_track_a(
    path: Path,
    training: bool,
    *,
    expected_rows: int | None = None,
) -> tuple[list[str], np.ndarray, dict[str, np.ndarray], np.ndarray | None]:
    fields = TRACK_A_PUBLIC + (("label",) if training else ())
    if not training:
        _check_blind_privacy(path, fields)
    rows = read_csv(path, fields)
    if expected_rows is not None and len(rows) != expected_rows:
        raise ValueError(f"Wrong row count in {path}: got {len(rows)}, expected {expected_rows}")
    ids = [r["id"] for r in rows]
    h = np.array([float(r["h"]) for r in rows], dtype=float)[:, None]
    if set(h.ravel().tolist()) != EXPECTED_H:
        raise ValueError(f"Unexpected nominal spacing set in {path}: {sorted(set(h.ravel().tolist()))}")
    views = {
        "equal_both": np.array([[float(r["equal_p1"]), float(r["equal_p2"])] for r in rows], dtype=float),
        "early_both": np.array([[float(r["early_p1"]), float(r["early_p2"])] for r in rows], dtype=float),
        "middle_both": np.array([[float(r["middle_p1"]), float(r["middle_p2"])] for r in rows], dtype=float),
        "late_both": np.array([[float(r["late_p1"]), float(r["late_p2"])] for r in rows], dtype=float),
        "early_cross": np.array([[float(r["early_px"])] for r in rows], dtype=float),
        "late_cross": np.array([[float(r["late_px"])] for r in rows], dtype=float),
    }
    y = np.array([predict.LABELS.index(r["label"]) for r in rows], dtype=int) if training else None
    return ids, h, views, y


def load_track_b(
    path: Path,
    training: bool,
    *,
    expected_rows: int | None = None,
) -> tuple[list[str], np.ndarray, dict[str, np.ndarray], np.ndarray | None]:
    fields = TRACK_B_PUBLIC + (("label",) if training else ())
    if not training:
        _check_blind_privacy(path, fields)
    rows = read_csv(path, fields)
    if expected_rows is not None and len(rows) != expected_rows:
        raise ValueError(f"Wrong row count in {path}: got {len(rows)}, expected {expected_rows}")
    ids = [r["id"] for r in rows]
    h = np.array([float(r["h"]) for r in rows], dtype=float)[:, None]
    if set(h.ravel().tolist()) != EXPECTED_H:
        raise ValueError(f"Unexpected nominal spacing set in {path}: {sorted(set(h.ravel().tolist()))}")
    views = {
        "equal_both": np.array([[float(r["equal_p1"]), float(r["equal_p2"])] for r in rows], dtype=float),
        "early_both": np.array([[float(r["early_p1"]), float(r["early_p2"])] for r in rows], dtype=float),
        "middle_both": np.array([[float(r["middle_p1"]), float(r["middle_p2"])] for r in rows], dtype=float),
        "late_both": np.array([[float(r["late_p1"]), float(r["late_p2"])] for r in rows], dtype=float),
    }
    y = np.array([predict.LABELS.index(r["label"]) for r in rows], dtype=int) if training else None
    return ids, h, views, y


def _run_job(job: tuple) -> tuple[str, str]:
    track, shared, out, ep_name, fit_name, verify_freeze, exp_train, exp_blind = job
    if verify_freeze:
        freeze()
    seals = load(shared / "data-seal.json")
    if track == "A":
        train_key = f"trackA_{ep_name}_{fit_name}"
        blind_key = f"trackA_{ep_name}_blind"
        arms = TRACK_A_ARMS
        for key in (train_key, blind_key):
            if sha(shared / f"{key}.csv.gz") != seals[key]:
                raise ValueError(f"Data checksum failure for {key}")
        train = load_track_a(shared / f"{train_key}.csv.gz", True, expected_rows=exp_train)
        test = load_track_a(shared / f"{blind_key}.csv.gz", False, expected_rows=exp_blind)
        pred_key = f"trackA_{ep_name}_{fit_name}"
    elif track == "B":
        train_key = f"trackB_{fit_name}"
        blind_key = "trackB_blind"
        arms = TRACK_B_ARMS
        for key in (train_key, blind_key):
            if sha(shared / f"{key}.csv.gz") != seals[key]:
                raise ValueError(f"Data checksum failure for {key}")
        train = load_track_b(shared / f"{train_key}.csv.gz", True, expected_rows=exp_train)
        test = load_track_b(shared / f"{blind_key}.csv.gz", False, expected_rows=exp_blind)
        pred_key = f"trackB_{fit_name}"
    else:
        raise ValueError(f"Unknown track: {track}")

    # h-only grouping via cells=h[:, None], both 2D and 1D views, zero-noise snapping never called
    predict.VIEWS = arms
    preds = predict.classify(train, test)
    target = out / f"pred-{pred_key}.csv.gz"
    write_csv(
        target,
        ("id", *arms),
        ([key, *(predict.LABELS[preds[arm][i]] for arm in arms)] for i, key in enumerate(test[0])),
    )
    return pred_key, sha(target)


def fit_all(
    shared: Path,
    out: Path,
    *,
    workers: int = 1,
    verify_freeze: bool = True,
    fits: tuple[str, ...] = FITS,
    expected_track_a_train: int | None = None,
    expected_track_a_blind: int | None = None,
    expected_track_b_train: int | None = None,
    expected_track_b_blind: int | None = None,
) -> tuple[str, dict[str, str]]:
    if verify_freeze:
        freeze()
    out.mkdir(exist_ok=False, parents=True)
    jobs: list[tuple] = []
    for ep_name, _ in TRACK_A_ENDPOINTS:
        for fit_name in fits:
            jobs.append(
                (
                    "A",
                    shared,
                    out,
                    ep_name,
                    fit_name,
                    verify_freeze,
                    expected_track_a_train,
                    expected_track_a_blind,
                )
            )
    for fit_name in fits:
        jobs.append(
            (
                "B",
                shared,
                out,
                None,
                fit_name,
                verify_freeze,
                expected_track_b_train,
                expected_track_b_blind,
            )
        )
    if workers == 1:
        hashes = dict(map(_run_job, jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            hashes = dict(pool.map(_run_job, jobs))
    dump(out / "prediction-seal.json", hashes)
    return sha(out / "prediction-seal.json"), hashes


def run(shared: Path, out: Path, workers: int) -> tuple[str, dict[str, str]]:
    n_cells = len(PROD_SETTINGS["h"]) * len(PROD_SETTINGS["sigmas"]) * len(PROD_SETTINGS["classes"])
    seal_sha, hashes = fit_all(
        shared,
        out,
        workers=workers,
        verify_freeze=True,
        fits=FITS,
        expected_track_a_train=n_cells * PROD_SETTINGS["trackA_train_per_stratum"],
        expected_track_a_blind=PROD_SETTINGS["trackA_total_blind_latents"],
        expected_track_b_train=n_cells * PROD_SETTINGS["trackB_train_per_stratum"],
        expected_track_b_blind=PROD_SETTINGS["trackB_total_blind_latents"],
    )
    print("predictions", seal_sha, len(hashes))
    return seal_sha, hashes


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("shared", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--workers", type=int, choices=range(1, 9), default=4)
    args = ap.parse_args()
    run(args.shared, args.out, args.workers)
