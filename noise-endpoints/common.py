"""Shared constants, schemas, feature maps, and commitment utilities for R36 noise endpoints."""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np
from predict import ratio_angle

HERE = Path(__file__).resolve().parent

SCHEDULE_ORDER = ("equal", "early", "middle", "late")
SCHEDULES = {
    "equal": (1.0 / 3.0, 2.0 / 3.0),
    "early": (0.20, 0.60),
    "middle": (0.40, 0.60),
    "late": (0.40, 0.80),
}
FITS = ("fit1", "fit2", "fit3", "fit4", "fit5")
TRACK_A_ENDPOINTS = (("f0", 0.0), ("f1", 1.0))
TRACK_B_FRACTIONS = (0.0, 0.1, 0.25, 0.5, 0.75, 0.9, 1.0)

PROD_SETTINGS = {
    "protocol_id": "r36-neon-noise-endpoints-v1.1",
    "h": [0.1, 0.35, 1.0],
    "primary_h": 0.35,
    "sigmas": [0.001, 0.005, 0.02],
    "classes": ["coast", "accel", "exp"],
    "schedules": {k: list(v) for k, v in SCHEDULES.items()},
    "fits": list(FITS),
    "trackA_endpoints": {"f0": 0.0, "f1": 1.0},
    "trackA_train_per_stratum": 800,
    "trackA_blind_per_stratum": 500,
    "trackA_primary_h_latents": 4500,
    "trackA_total_blind_latents": 13500,
    "trackB_fractions": list(TRACK_B_FRACTIONS),
    "trackB_train_per_stratum": 800,
    "trackB_blind_per_stratum": 100,
    "trackB_total_blind_latents": 18900,
    "grouping": "h_only",
    "zero_noise_snapping": False,
    "independent_interior_streams": True,
    "s1_tol_rad": 1e-10,
    "s1_mask": "endpoint_redraws == 0",
    "s2_split": "outcome_blind_250_250_per_cell",
    "s2_bonferroni_cells": 27,
    "s2_bonferroni_alpha": 0.05 / 27.0,
    "s3_equiv_margin_pp": 0.50,
    "practical_margin_pp": 0.30,
    "k_family_size": 4,
}

TRACK_A_FEATURES = tuple(f"{s}_{c}" for s in SCHEDULE_ORDER for c in ("p1", "p2", "px"))
TRACK_A_PUBLIC = ("id", "h", *TRACK_A_FEATURES)
TRACK_A_ARMS = (
    "equal_both",
    "early_both",
    "middle_both",
    "late_both",
    "early_cross",
    "late_cross",
)
TRACK_A_AUDIT = (
    "id",
    "latent",
    "h",
    "sigma",
    "f",
    "label",
    "ks_half",
    "T",
    "gain",
    "offset",
    "start",
    "t0",
    "tend",
    "a",
    "e",
    "equal_t1",
    "equal_t2",
    "equal_b",
    "equal_c",
    "early_t1",
    "early_t2",
    "early_b",
    "early_c",
    "middle_t1",
    "middle_t2",
    "middle_b",
    "middle_c",
    "late_t1",
    "late_t2",
    "late_b",
    "late_c",
    "endpoint_redraws",
    "equal_redraws",
    "early_redraws",
    "middle_redraws",
    "late_redraws",
)

TRACK_B_FEATURES = tuple(f"{s}_{c}" for s in SCHEDULE_ORDER for c in ("p1", "p2"))
TRACK_B_PUBLIC = ("id", "h", *TRACK_B_FEATURES)
TRACK_B_ARMS = ("equal_both", "early_both", "middle_both", "late_both")
TRACK_B_AUDIT = (
    "id",
    "latent",
    "h",
    "sigma",
    "f",
    "label",
    "T",
    "gain",
    "offset",
    "start",
    "t0",
    "tend",
    "a",
    "e",
    "equal_t1",
    "equal_t2",
    "equal_b",
    "equal_c",
    "early_t1",
    "early_t2",
    "early_b",
    "early_c",
    "middle_t1",
    "middle_t2",
    "middle_b",
    "middle_c",
    "late_t1",
    "late_t2",
    "late_b",
    "late_c",
    "endpoint_redraws",
    "equal_redraws",
    "early_redraws",
    "middle_redraws",
    "late_redraws",
)

FORBIDDEN_BLIND_COLUMNS = frozenset({"label", "sigma", "f", "latent", "ks_half"})

FROZEN = (
    "PROTOCOL.md",
    "original_generator.py",
    "predict.py",
    "common.py",
    "generate.py",
    "fit.py",
    "score.py",
    "compute_endpoint_predictions.py",
    "endpoint_theory_checks.json",
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path: Path, obj: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n")


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def commitment_payload(root: Path = HERE) -> dict:
    return {
        "files": {name: sha(root / name) for name in FROZEN},
        "settings": PROD_SETTINGS,
    }


def freeze(write: bool = False, root: Path = HERE) -> str:
    current = commitment_payload(root)
    seal = root / "commitment.json"
    if write:
        dump(seal, current)
    if load(seal) != current:
        raise ValueError("Frozen protocol, source, or settings changed")
    return sha(seal)


def write_csv(path: Path, fields: tuple[str, ...] | list[str], rows) -> None:
    with (
        path.open("xb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0, compresslevel=5) as z,
        io.TextIOWrapper(z, encoding="ascii", newline="") as text,
    ):
        w = csv.writer(text, lineterminator="\n")
        w.writerow(fields)
        w.writerows(rows)


def read_csv(path: Path, fields: tuple[str, ...] | list[str]) -> list[dict[str, str]]:
    expected = list(fields)
    with gzip.open(path, "rt", encoding="ascii", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != expected:
            raise ValueError(f"Bad schema in {path}: got {reader.fieldnames}, expected {expected}")
        rows = list(reader)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError(f"Duplicate public ID in {path}")
    return rows


def observe_noiseless(label: str, t: float, T: float, gain: float, offset: float) -> float:
    if label == "coast":
        p = t
    elif label == "accel":
        p = t / (1.0 + t / T)
    elif label == "exp":
        p = -T * math.expm1(-t / T)
    else:
        raise ValueError(f"Unknown motion class: {label}")
    return offset + gain * p


def compute_angles(
    a: np.ndarray,
    b: np.ndarray,
    c: np.ndarray,
    e: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Compute (phi_1, phi_2, phi_X) using predict.ratio_angle with zero-noise snapping off."""
    u, v, w = b - a, c - b, e - c
    p1 = ratio_angle(v, u)
    p2 = ratio_angle(w, v)
    size = np.maximum.reduce((np.abs(u), np.abs(v), np.abs(w)))
    size = np.where(size == 0, 1.0, size)
    un, vn, wn = u / size, v / size, w / size
    px = ratio_angle((un + vn) * (vn + wn), vn * (un + vn + wn))
    return p1, p2, px


if __name__ == "__main__":
    print(freeze(write=True))
