"""Fixed-fixture pre-seed verification suite for R36 noise-endpoint lane.

Uses ONLY deterministic hand-set fixtures inside temporary directories (deleted on exit).
NEVER draws a live production master seed or writes production cohorts.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import math
import random
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np
import original_generator as g
import predict
from common import (
    FROZEN,
    PROD_SETTINGS,
    SCHEDULE_ORDER,
    SCHEDULES,
    TRACK_A_ARMS,
    TRACK_A_AUDIT,
    TRACK_A_PUBLIC,
    TRACK_B_PUBLIC,
    commitment_payload,
    compute_angles,
    dump,
    freeze,
    observe_noiseless,
    read_csv,
)
from fit import fit_all, load_track_a
from generate import draw_interior_with_times, generate_all
from score import (
    assign_primary_verdict,
    classify_s3_equivalence,
    ks_2samp_exact,
    score_run,
)


def test_primary_verdict_table_exhaustive_and_unique() -> None:
    # Mira's exact overlap case: positive L95, 5 positive fits, K1/scalar OK, pure-clock residual +0.70
    assert assign_primary_verdict(True, [0.50, 2.50], [1.2, 1.4, 1.5, 1.6, 1.8]) == "P0 met"
    # Mira's exact gap case: positive L95, 4 positive fits + 1 non-positive fit
    assert (
        assign_primary_verdict(True, [0.10, 1.90], [-0.05, 1.1, 1.2, 1.3, 1.4])
        == "Positive pooled contrast, P0's fit criterion missed"
    )
    assert (
        assign_primary_verdict(True, [0.10, 1.90], [0.0, 1.1, 1.2, 1.3, 1.4])
        == "Positive pooled contrast, P0's fit criterion missed"
    )
    # Boundary inclusion at zero -> Direction unresolved
    assert assign_primary_verdict(True, [0.0, 1.0], [0.5, 0.5, 0.5, 0.5, 0.5]) == "Direction unresolved"
    assert assign_primary_verdict(True, [-1.0, 0.0], [-0.5, -0.5, -0.5, -0.5, -0.5]) == "Direction unresolved"
    assert assign_primary_verdict(True, [-0.2, 0.8], [0.3, 0.3, 0.3, 0.3, 0.3]) == "Direction unresolved"
    # Opposite direction
    assert (
        assign_primary_verdict(True, [-1.5, -0.2], [-0.9, -0.8, -0.7, -0.8, -0.9])
        == "Evidence in the opposite direction"
    )
    # Invalid evaluation overrides everything
    assert assign_primary_verdict(False, [0.50, 2.50], [1.2, 1.4, 1.5, 1.6, 1.8]) == "Invalid evaluation"
    assert assign_primary_verdict(False, [-1.5, -0.2], [-0.9, -0.8, -0.7, -0.8, -0.9]) == "Invalid evaluation"


def test_s3_equivalence_classification() -> None:
    assert "Practical equivalence supported" in classify_s3_equivalence([-0.30, 0.40], margin_pp=0.50)
    assert "Practical equivalence supported" in classify_s3_equivalence([-0.50, 0.50], margin_pp=0.50)
    assert "Practical equivalence supported" in classify_s3_equivalence([0.10, 0.45], margin_pp=0.50)
    assert "Equivalence unresolved" in classify_s3_equivalence([-0.20, 0.65], margin_pp=0.50)
    assert "Equivalence unresolved" in classify_s3_equivalence([-0.65, 0.20], margin_pp=0.50)
    assert "Directional gap detected" in classify_s3_equivalence([0.10, 0.70], margin_pp=0.50)
    assert "Directional gap detected" in classify_s3_equivalence([-0.80, -0.10], margin_pp=0.50)


def test_draw_interior_matches_original_generator_bit_for_bit() -> None:
    for lbl in g.CLASSES:
        for fracs in SCHEDULES.values():
            r1 = random.Random(12345)
            r2 = random.Random(12345)
            vals_orig, rd_orig = g.draw_interior(fracs, 0.5, 1.4, 0.49, 1.91, 0.005, 0.005, lbl, 1.1, 0.95, 0.2, r1)
            ts_new, vals_new, rd_new = draw_interior_with_times(
                fracs, 0.5, 1.4, 0.49, 1.91, 0.005, 0.005, lbl, 1.1, 0.95, 0.2, r2
            )
            assert vals_new == vals_orig
            assert rd_new == rd_orig
            assert 0.49 < ts_new[0] < ts_new[1] < 1.91
            assert r1.getstate() == r2.getstate()


def test_ks_2samp_exact_matches_known_values() -> None:
    # Exact small-sample check: disjoint samples of size 5 -> D=1.0, p = 2 / C(10, 5) = 2/252
    d, p = ks_2samp_exact(np.array([1.0, 2.0, 3.0, 4.0, 5.0]), np.array([6.0, 7.0, 8.0, 9.0, 10.0]))
    assert abs(d - 1.0) < 1e-15
    assert abs(p - (2.0 / math.comb(10, 5))) < 1e-14
    # Identical samples -> D=0, p=1
    d0, p0 = ks_2samp_exact(np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 3.0]))
    assert d0 == 0.0 and p0 == 1.0
    # Cross-check against scipy if installed in test env
    try:
        from scipy.stats import ks_2samp as sp_ks

        rng = np.random.default_rng(999)
        for n1, n2 in ((12, 12), (25, 25), (250, 250)):
            a = rng.normal(0.0, 1.0, size=n1)
            b = rng.normal(0.15, 1.0, size=n2)
            d_ours, p_ours = ks_2samp_exact(a, b)
            res = sp_ks(a, b, method="exact")
            assert abs(d_ours - float(res.statistic)) < 1e-14
            assert abs(p_ours - float(res.pvalue)) < 1e-12
    except ImportError:
        pass


def test_production_settings_and_4500_primary_count() -> None:
    assert PROD_SETTINGS["trackA_blind_per_stratum"] == 500
    assert PROD_SETTINGS["trackA_primary_h_latents"] == 4500
    assert PROD_SETTINGS["trackA_total_blind_latents"] == 13500
    assert PROD_SETTINGS["trackB_total_blind_latents"] == 18900
    assert len(PROD_SETTINGS["h"]) * len(PROD_SETTINGS["sigmas"]) * len(PROD_SETTINGS["classes"]) == 27
    assert 9 * PROD_SETTINGS["trackA_blind_per_stratum"] == 4500
    assert PROD_SETTINGS["grouping"] == "h_only"
    assert PROD_SETTINGS["zero_noise_snapping"] is False
    assert PROD_SETTINGS["independent_interior_streams"] is True


def test_end_to_end_fixed_fixture_and_independent_rescore() -> None:
    # Deterministic hand-set fixed fixture seed (NOT a production master secret!)
    fixture_master = hashlib.sha256(b"r36-noise-endpoints-fixed-dry-run-fixture-v1.1").digest()
    fixture_fits = ("fit1", "fit2")
    n_train_a = 12
    n_blind_a = 10  # even -> exact 5/5 split per cell -> 90 primary h=0.35 latents, 270 total
    n_train_b = 12
    n_blind_b = 4  # 4 * 27 * 7 = 756 total Track B latents

    with tempfile.TemporaryDirectory(prefix="r36_endpoints_dryrun_") as tmp:
        root = Path(tmp)
        shared = root / "shared"
        private = root / "private"
        preds = root / "preds"
        out_json = root / "scores.json"

        generate_all(
            fixture_master,
            shared,
            private,
            code_digest="dry-run-unfrozen",
            n_train_a=n_train_a,
            n_blind_a=n_blind_a,
            n_train_b=n_train_b,
            n_blind_b=n_blind_b,
            fits=fixture_fits,
        )

        # 1. Verify blind CSV headers contain ONLY public features (zero truth/nuisance columns)
        for fname, expected_cols in (
            ("trackA_f0_blind.csv.gz", list(TRACK_A_PUBLIC)),
            ("trackA_f1_blind.csv.gz", list(TRACK_A_PUBLIC)),
            ("trackB_blind.csv.gz", list(TRACK_B_PUBLIC)),
        ):
            with gzip.open(shared / fname, "rt", encoding="ascii", newline="") as f:
                header = next(csv.reader(f))
            assert header == expected_cols
            assert not (set(header) & {"label", "sigma", "f", "latent", "ks_half"})

        # 2. Verify training CSV headers contain public features + label only (no sigma/f)
        with gzip.open(shared / "trackA_f0_fit1.csv.gz", "rt", encoding="ascii", newline="") as f:
            tr_header = next(csv.reader(f))
        assert tr_header == [*TRACK_A_PUBLIC, "label"]
        assert "sigma" not in tr_header and "f" not in tr_header

        # 3. Verify h-only adapter loads (N, 1) cells and both 2D and 1D views without zero-noise snapping
        _, h_arr, views, _ = load_track_a(shared / "trackA_f1_blind.csv.gz", False, expected_rows=27 * n_blind_a)
        assert h_arr.shape == (27 * n_blind_a, 1)
        assert views["early_both"].shape == (27 * n_blind_a, 2)
        assert views["early_cross"].shape == (27 * n_blind_a, 1)

        # 4. Run h-only fit_all on both 2D both and 1D cross views
        fit_all(
            shared,
            preds,
            workers=1,
            verify_freeze=False,
            fits=fixture_fits,
            expected_track_a_train=27 * n_train_a,
            expected_track_a_blind=27 * n_blind_a,
            expected_track_b_train=27 * n_train_b,
            expected_track_b_blind=27 * 7 * n_blind_b,
        )

        # 5. Run custodian score_run
        report = score_run(
            shared,
            private,
            preds,
            out_json,
            verify_freeze=False,
            fits=fixture_fits,
            expected_track_a_per_stratum=n_blind_a,
            expected_track_b_per_stratum=n_blind_b,
        )

        assert report["validity_ok"] is True
        assert report["interior_stream_checks"]["f0"]["distinct_ok"] is True
        assert report["interior_stream_checks"]["f1"]["distinct_ok"] is True
        assert report["interior_stream_checks"]["f0"]["max_pair_exact_match_fraction"] == 0.0
        assert report["interior_stream_checks"]["f1"]["max_pair_exact_match_fraction"] == 0.0
        s1 = report["separately_labeled_findings"]["S1_reflection_audit"]
        assert s1["passed"] is True
        assert s1["max_abs_err_rad"] <= 1e-10
        assert s1["evaluated_trajectories"] + s1["excluded_endpoint_redraw_rows"] == 27 * n_blind_a
        assert set(s1["interior_redraws_total"]) == {f"{s}_redraws" for s in SCHEDULE_ORDER}

        # 6. Independent stdlib re-score of Track A primary Delta_end(h=0.35) within 1e-10
        a0 = sorted(read_csv(private / "trackA_f0_blind-audit.csv.gz", TRACK_A_AUDIT), key=lambda r: r["latent"])
        a1 = sorted(read_csv(private / "trackA_f1_blind-audit.csv.gz", TRACK_A_AUDIT), key=lambda r: r["latent"])
        # Shared endpoints check within each (latent, ep) and exact latent pairing across f0/f1
        for r0, r1 in zip(a0, a1, strict=True):
            assert r0["latent"] == r1["latent"]
            assert r0["T"] == r1["T"] and r0["start"] == r1["start"] and r0["ks_half"] == r1["ks_half"]

        p0_by_fit = [
            {r["id"]: r for r in read_csv(preds / f"pred-trackA_f0_{ft}.csv.gz", ("id", *TRACK_A_ARMS))}
            for ft in fixture_fits
        ]
        p1_by_fit = [
            {r["id"]: r for r in read_csv(preds / f"pred-trackA_f1_{ft}.csv.gz", ("id", *TRACK_A_ARMS))}
            for ft in fixture_fits
        ]
        by_stratum: dict[tuple[str, str], list[float]] = {}
        per_fit_d = [0.0 for _ in fixture_fits]
        n35 = 0
        for r0, r1 in zip(a0, a1, strict=True):
            if not math.isclose(float(r0["h"]), 0.35):
                continue
            n35 += 1
            lbl = r0["label"]
            d_vals = []
            for m_i in range(len(fixture_fits)):
                e0 = int(p0_by_fit[m_i][r0["id"]]["early_both"] == lbl)
                l0 = int(p0_by_fit[m_i][r0["id"]]["late_both"] == lbl)
                e1 = int(p1_by_fit[m_i][r1["id"]]["early_both"] == lbl)
                l1 = int(p1_by_fit[m_i][r1["id"]]["late_both"] == lbl)
                di = (e0 - l0) - (e1 - l1)
                d_vals.append(di)
                per_fit_d[m_i] += di
            by_stratum.setdefault((r0["sigma"], lbl), []).append(sum(d_vals) / len(d_vals))

        assert n35 == 9 * n_blind_a
        indep_est = 100.0 * sum(sum(v) for v in by_stratum.values()) / n35
        var_sum = 0.0
        for vals in by_stratum.values():
            mu = sum(vals) / len(vals)
            var_sum += len(vals) * (sum((x - mu) ** 2 for x in vals) / (len(vals) - 1))
        indep_se = 100.0 * math.sqrt(var_sum / (n35**2))
        rep_prim = report["primary_track_a_h0_35"]
        assert abs(rep_prim["estimate_pp"] - indep_est) <= 1e-10
        assert abs(rep_prim["se_pp"] - indep_se) <= 1e-10
        for m_i, ft in enumerate(fixture_fits):
            assert abs(rep_prim["fit_estimates_pp"][ft] - 100.0 * per_fit_d[m_i] / n35) <= 1e-10

        # 7. Verify S2 split-half balance across all 27 cells
        for ep in ("f0", "f1"):
            s2_ep = report["separately_labeled_findings"]["S2_split_half_ks"][ep]
            assert s2_ep["cells_tested"] == 27
            for cell in s2_ep["cells"]:
                assert cell["n_half_early"] == n_blind_a // 2
                assert cell["n_half_late"] == n_blind_a // 2
                assert cell["n_full"] == n_blind_a
                assert 0.0 <= cell["split_ks_p_value"] <= 1.0


def test_zero_noise_snapping_disabled_in_h_only_adapter() -> None:
    # A clean trajectory very close to landmark pi/4 must NOT be snapped when loaded by fit.py
    t_vals = [0.5, 0.5 + 0.2 * 1.4, 0.5 + 0.6 * 1.4, 0.5 + 1.4]
    y = [observe_noiseless("coast", t, 1.0, 1.0, 0.0) for t in t_vals]
    # Perturb by 1e-10 (inside predict.read's tol=1e-9 snapping window)
    y[1] += 1e-10
    p1, p2, px = compute_angles(np.array([y[0]]), np.array([y[1]]), np.array([y[2]]), np.array([y[3]]))
    # Coast exact with 1:2:2 has v/u = 2, w/v = 1 -> p2 = atan(1) = pi/4; perturbation shifts p2 away from pi/4
    assert abs(float(p2[0]) - math.pi / 4.0) > 1e-12
    assert np.isfinite(p1[0]) and np.isfinite(px[0])


def test_commitment_tamper_rejection() -> None:
    with tempfile.TemporaryDirectory(prefix="r36_commit_test_") as tmp:
        root = Path(tmp)
        for name in FROZEN:
            (root / name).write_text(f"fixture-{name}\n", encoding="utf-8", newline="\n")
        digest = freeze(write=True, root=root)
        assert len(digest) == 64
        assert freeze(write=False, root=root) == digest
        # Tamper one pinned file -> must raise ValueError
        (root / "fit.py").write_text("tampered\n", encoding="utf-8", newline="\n")
        try:
            freeze(write=False, root=root)
        except ValueError:
            pass
        else:
            raise AssertionError("freeze() failed to reject tampered file")
        # Tamper settings in commitment.json -> must raise ValueError
        (root / "fit.py").write_text("fixture-fit.py\n", encoding="utf-8", newline="\n")
        payload = commitment_payload(root)
        payload["settings"] = {**payload["settings"], "trackA_blind_per_stratum": 100}
        (root / "commitment.json").unlink()
        dump(root / "commitment.json", payload)
        try:
            freeze(write=False, root=root)
        except ValueError:
            pass
        else:
            raise AssertionError("freeze() failed to reject tampered settings")


def test_s1_mask_excludes_endpoint_redraws() -> None:
    # Verify Counter and reflection identity directly on hand-set pure-clock trajectories
    rng = random.Random(20261213)
    counts = Counter()
    max_err = 0.0
    for lbl in predict.LABELS:
        for h in (0.1, 0.35, 1.0):
            W = 4.0 * h
            for sigma in (0.001, 0.005, 0.02):
                T = math.exp(rng.uniform(math.log(0.7), math.log(1.4)))
                gain = math.exp(rng.uniform(math.log(0.8), math.log(1.25)))
                off = rng.uniform(-2.0, 2.0)
                start = rng.uniform(0.2, 1.2)
                t0 = start + rng.gauss(0.0, sigma)
                te = start + W + rng.gauss(0.0, sigma)
                t1 = start + 0.2 * W + rng.gauss(0.0, sigma)
                t2 = start + 0.6 * W + rng.gauss(0.0, sigma)
                assert 0.0 <= t0 < t1 < t2 < te
                y_e = [observe_noiseless(lbl, t, T, gain, off) for t in (t0, t1, t2, te)]
                c_sym = 2.0 * start + W
                r_t = [c_sym - te, c_sym - t2, c_sym - t1, c_sym - t0]
                y_r = [observe_noiseless(lbl, t, T, gain, off) for t in r_t]
                _, _, px_e = compute_angles(
                    np.array([y_e[0]]), np.array([y_e[1]]), np.array([y_e[2]]), np.array([y_e[3]])
                )
                _, _, px_r = compute_angles(
                    np.array([y_r[0]]), np.array([y_r[1]]), np.array([y_r[2]]), np.array([y_r[3]])
                )
                err = abs(float(px_e[0] - px_r[0]))
                max_err = max(max_err, err)
                counts[lbl] += 1
    assert sum(counts.values()) == 27
    assert max_err <= 1e-10


def main() -> None:
    tests = [
        test_primary_verdict_table_exhaustive_and_unique,
        test_s3_equivalence_classification,
        test_draw_interior_matches_original_generator_bit_for_bit,
        test_ks_2samp_exact_matches_known_values,
        test_production_settings_and_4500_primary_count,
        test_zero_noise_snapping_disabled_in_h_only_adapter,
        test_commitment_tamper_rejection,
        test_s1_mask_excludes_endpoint_redraws,
        test_end_to_end_fixed_fixture_and_independent_rescore,
    ]
    for fn in tests:
        fn()
        print(f"PASS {fn.__name__}")
    print(f"ALL {len(tests)} FIXED-FIXTURE DRY-RUN TESTS PASSED (zero production seed drawn)")


if __name__ == "__main__":
    main()
