"""Replay every held-out intervention with the archived NumPy weights."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np


def fields(path):
    with path.open(newline="") as stream:
        return list(csv.DictReader(stream))


def column(rows, key):
    return np.array([int(row[key]) for row in rows])


def main():
    root = Path(__file__).resolve().parent / "run"
    seal = json.loads((root / "seal.json").read_bytes())
    masks = np.arange(8192)
    inputs = 2 * ((masks[:, None] & (1 << np.arange(13))) != 0) - 1
    totals = np.zeros(4, dtype=int)
    forecast_file = hashlib.sha256(b"seed,mask,predicted_flip\n")
    for seed in ("41", "42", "43"):
        weight_file = root / f"weights-{seed}.npz"
        assert hashlib.sha256(weight_file.read_bytes()).hexdigest() == seal["file_sha256"][weight_file.name]
        pred = fields(root / f"predictions-{seed}.csv")
        obs = fields(root / f"outcomes-{seed}.csv")
        assert np.array_equal(masks, column(pred, "mask"))
        assert np.array_equal(masks, column(obs, "mask"))
        hold = column(pred, "holdout").astype(bool)
        unit = seal["choices"][seed]["unit"]
        with np.load(weight_file, allow_pickle=False) as w:
            h1 = np.maximum(inputs @ w["w1"] + w["b1"], 0)
            z = h1 @ w["w2"] + w["b2"]
            dz = -h1[:, [unit]] * w["w2"][unit]
            active = z > 0
            crossed = active != (z + dz > 0)
            logits = (np.maximum(z, 0) @ w["w3"] + w["b3"]).ravel()
            first = logits + ((dz * active) @ w["w3"]).ravel()
            residual = np.where(crossed, np.maximum(z + dz, 0) - np.maximum(z, 0) - dz * active, 0)
            corrected = first + (residual @ w["w3"]).ravel()
            h1[:, unit] = 0
            direct = (np.maximum(h1 @ w["w2"] + w["b2"], 0) @ w["w3"] + w["b3"]).ravel()
        calls = (logits >= 0) != (first >= 0)
        errors = (first >= 0) != (direct >= 0)
        assert np.array_equal(calls, column(pred, "route_flip"))
        assert np.array_equal(direct >= 0, column(obs, "after"))
        assert np.array_equal(crossed.any(axis=1), column(obs, "downstream_pattern_changed"))
        assert not np.any(errors & ~crossed.any(axis=1))
        assert np.allclose(corrected, direct, atol=1e-10, rtol=0)
        for mask, call in zip(masks, calls):
            forecast_file.update(f"{seed},{mask},{int(call)}\n".encode("ascii"))
        counts = np.array([hold.sum(), (hold & crossed.any(axis=1)).sum(),
                           (hold & errors).sum(), (hold & ((corrected >= 0) != (direct >= 0))).sum()])
        print(seed, "holdout, gate changes, first-order errors, corrected errors:", counts.tolist())
        totals += counts
    assert totals.tolist() == [6144, 2053, 39, 0]
    assert forecast_file.hexdigest() == "3887deb0160299ad0e9a3d7e92fcfb0b5b086e4f1caea846c0c8c65c5512c06b"
    print("Totals:", totals.tolist(), "Verified forecast SHA-256:", forecast_file.hexdigest())


if __name__ == "__main__":
    main()
