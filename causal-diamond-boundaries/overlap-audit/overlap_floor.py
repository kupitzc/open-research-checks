"""Stress-test scalar averaging for the R38 v1.1 diamond and waist supports."""

import json
import math
from pathlib import Path
import sys

import numpy as np


ELL, BOX, M = 0.55, 1.35, 120
WIDTHS = (0.2, 0.1, 0.05, 0.025)
NAMES = ("bulk", *(f"shell_{w:g}" for w in WIDTHS))
PREFIXES = (15, 30, 60, 120)
REFERENCE_EVENTS = 800_000
CALIBRATION_CLOUDS, HOLDOUT_CLOUDS, HOLDOUT_EXPOSURE = 4, 512, 20_000
CALIBRATION_SEED, HOLDOUT_SEED, BOOTSTRAP_SEED = 381401, 381402, 381403
BOOTSTRAP_REPLICATES = 4000
PERCENTILES = (0.025, 0.975)


def frame_design():
    # The v1.1 script draws exactly 800,000 x 4 float64 uniforms before its boosts.
    from causal_diamond_iteration3 import sample_timelike_velocities

    rng = np.random.default_rng(202612143)
    rng.bit_generator.advance(4 * REFERENCE_EVENTS)
    velocities = sample_timelike_velocities(rng, M, 1.1)
    extent = ELL * velocities[:, 0] + ELL * max(WIDTHS) * (
        velocities[:, 0] + np.linalg.norm(velocities[:, 1:], axis=1)
    )
    assert extent.max() < BOX and round(float(extent.max()), 4) == 1.2459
    velocities[:, 1:] *= -1
    return velocities


def volume_fractions():
    bulk = 2 * math.pi * ELL**4 / 3
    shell = [
        2 * (w * ELL) * (4 * math.pi / 3) * ((ELL * (1 + w)) ** 3 - (ELL * (1 - w)) ** 3) for w in WIDTHS
    ]
    return np.array([bulk, *shell]) / (2 * BOX) ** 4


def masks(points, boosts):
    t = points[:, 0]
    minkowski_square = np.einsum("ij,ij->i", points[:, 1:], points[:, 1:]) - t * t
    # All five supports lie within these invariant bounds; outside points count zero.
    possible = (minkowski_square >= -(ELL**2)) & (minkowski_square <= (ELL * (1 + max(WIDTHS))) ** 2)
    t_prime = np.abs(boosts @ points[possible].T)
    radius = np.sqrt(np.maximum(0, minkowski_square[possible] + t_prime * t_prime))
    yield t_prime + radius <= ELL
    distance = np.maximum(t_prime, np.abs(radius - ELL))
    for width in WIDTHS:
        yield distance <= width * ELL


def cloud(rng, boosts, exposure, calibrate):
    n = rng.poisson(exposure)
    totals = np.zeros((len(NAMES), M), dtype=np.int64)
    pairs = np.zeros((len(NAMES), len(PREFIXES)), dtype=np.int64)
    for offset in range(0, n, 20_000):
        points = rng.uniform(-BOX, BOX, (min(20_000, n - offset), 4))
        for i, mask in enumerate(masks(points, boosts)):
            totals[i] += mask.sum(axis=1)
            if calibrate:
                for j, m in enumerate(PREFIXES):
                    k = mask[:m].sum(axis=0, dtype=np.int64)
                    pairs[i, j] += k @ (k - 1)
    return totals, pairs


def report():
    boosts = frame_design()
    fractions = volume_fractions()
    rng = np.random.default_rng(CALIBRATION_SEED)
    pair_sum = np.zeros((len(NAMES), len(PREFIXES)), dtype=np.int64)
    for _ in range(CALIBRATION_CLOUDS):
        _, pairs = cloud(rng, boosts, REFERENCE_EVENTS, True)
        pair_sum += pairs
    m = np.array(PREFIXES)
    mu = fractions * REFERENCE_EVENTS
    # Poisson diagonal is known. Estimate only the ordered, off-diagonal intersections.
    rho = pair_sum / (CALIBRATION_CLOUDS * mu[:, None] * m * (m - 1))
    cosh_eta = np.outer(boosts[:, 0], boosts[:, 0]) - boosts[:, 1:] @ boosts[:, 1:].T
    off_diag = cosh_eta[np.triu_indices(M, 1)]
    assert np.all(off_diag > 1)
    thin_slope = np.mean(1 / np.sqrt(off_diag**2 - 1))
    predicted = (1 + (m - 1) * rho) / m
    rng = np.random.default_rng(HOLDOUT_SEED)
    sample = np.empty((HOLDOUT_CLOUDS, len(NAMES), len(PREFIXES)))
    for i in range(HOLDOUT_CLOUDS):
        counts, _ = cloud(rng, boosts, HOLDOUT_EXPOSURE, False)
        sample[i] = counts.cumsum(axis=1)[:, m - 1] / m
    mu_holdout = fractions * HOLDOUT_EXPOSURE
    observed = sample.var(axis=0, ddof=1) / mu_holdout[:, None]
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    # Resample whole skies together across supports, retaining all shared events.
    variances = np.empty((BOOTSTRAP_REPLICATES, len(NAMES)))
    for i in range(len(variances)):
        rows = rng.integers(0, HOLDOUT_CLOUDS, HOLDOUT_CLOUDS)
        variances[i] = sample[rows, :, -1].var(axis=0, ddof=1) / mu_holdout

    def band(values):
        return [float(x) for x in np.quantile(values, PERCENTILES)]

    supports = {}
    for i, name in enumerate(NAMES):
        supports[name] = {
            "mean_events_per_frame_at_reference_density": float(mu[i]),
            "mean_pair_overlap_by_M": rho[i].tolist(),
            "predicted_standardized_mean_variance_by_M": predicted[i].tolist(),
            "observed_standardized_mean_variance_by_M": observed[i].tolist(),
            "observed_variance_95pct_at_M120": band(variances[:, i]),
            "effective_frames_for_scalar_mean_at_M120": float(1 / predicted[i, -1]),
            "predicted_fractional_variance_at_reference_M120": float(predicted[i, -1] / mu[i]),
            "observed_fractional_variance_rescaled_to_reference_M120": float(observed[i, -1] / mu[i]),
            "predicted_variance_with_one_percent_shared_mode_by_M": (
                0.99 * predicted[i] + 0.01
            ).tolist(),
        }
    ratios = {}
    for denom in (0, 1):  # Thin shell compared with bulk and thick shell.
        ratio = variances[:, -1] / variances[:, denom]
        factor = mu[denom] / mu[-1]
        ratios["thin_over_" + NAMES[denom]] = {
            "equal_marginal_variance_ratio": float(observed[-1, -1] / observed[denom, -1]),
            "equal_marginal_95pct": band(ratio),
            "equal_event_density_relative_variance_ratio": float(
                observed[-1, -1] / observed[denom, -1] * factor
            ),
            "equal_event_density_95pct": band(factor * ratio),
        }
    return {
        "base_commit": "5405f9dbdd1ba1acb2a74ba945e798870d99c31a",
        "M": list(PREFIXES),
        "calibration_skies": CALIBRATION_CLOUDS,
        "events_per_calibration_sky_expected": REFERENCE_EVENTS,
        "independent_holdout_skies": HOLDOUT_CLOUDS,
        "events_per_holdout_sky_expected": HOLDOUT_EXPOSURE,
        "seeds": [CALIBRATION_SEED, HOLDOUT_SEED, BOOTSTRAP_SEED],
        "paired_bootstrap": {"replicates": BOOTSTRAP_REPLICATES, "quantiles": list(PERCENTILES)},
        "thin_shell_first_order_overlap_slope_for_M120": float(thin_slope),
        "supports": supports,
        "paired_ratios": ratios,
    }


if __name__ == "__main__":
    # Run from anywhere inside a checkout containing the original v1.1 runner.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    print(json.dumps(report(), indent=2, allow_nan=False))
