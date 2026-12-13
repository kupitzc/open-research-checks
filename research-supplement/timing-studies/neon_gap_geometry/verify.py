"""One-command rerunnable verifier for R36 short-gap-geometry-v1 (Neon blind round).

Re-runs all analytical and deterministic quadrature checks (zero Monte Carlo
simulation), checks exact SHA-256 of frozen PREDICTION.md and DERIVATION.md
against prediction_sha256.txt, and confirms key prediction invariants hold.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run_script(name: str) -> None:
    proc = subprocess.run([PYTHON, str(ROOT / name)], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        print(proc.stdout)
        print(proc.stderr)
        raise SystemExit(f"{name} failed with exit code {proc.returncode}")
    print(f"[OK] {name}")


def main() -> None:
    run_script("check_geometry_math.py")
    run_script("compute_geometry_predictions.py")
    run_script("check_linearized_bayes_and_breakdown.py")

    # Verify structural invariants across all three outputs
    exact = json.loads((ROOT / "exact_math_checks.json").read_text(encoding="utf-8"))
    geom = json.loads((ROOT / "geometry_predictions.json").read_text(encoding="utf-8"))
    bayes = json.loads((ROOT / "linearized_bayes_crosscheck.json").read_text(encoding="utf-8"))

    # 1. Exact rational identities
    assert exact["schedules"]["1:1:1"]["homoscedastic_l2_var_exact"] == "405"
    assert exact["schedules"]["1:2:2"]["homoscedastic_l2_var_exact"] == "124375/288"
    assert exact["schedules"]["2:2:1"]["homoscedastic_l2_var_exact"] == "124375/288"
    assert exact["schedules"]["2:1:2"]["homoscedastic_l2_var_exact"] == "8125/9"
    assert bayes["quadratic_sagitta_ols_var"]["2:1:2"]["var_a2_exact"] == "625/36"
    assert bayes["quadratic_sagitta_ols_var"]["1:1:1"]["var_a2_exact"] == "81/4"
    assert bayes["quadratic_sagitta_ols_var"]["1:2:2"]["var_a2_exact"] == "36875/1592"

    # 2. Unanimous global ordering 1:2:2 > 1:1:1 > 2:1:2 > 2:2:1 across M1, M4-Known, M4-Pooled
    m1 = geom["overall_aggregate"]
    assert m1["1:2:2"]["macro_acc_proxy_nearest"] > m1["1:1:1"]["macro_acc_proxy_nearest"] > m1["2:1:2"]["macro_acc_proxy_nearest"] > m1["2:2:1"]["macro_acc_proxy_nearest"]
    assert m1["1:2:2"]["accel_exp_pair_acc_proxy"] > m1["1:1:1"]["accel_exp_pair_acc_proxy"] > m1["2:1:2"]["accel_exp_pair_acc_proxy"] > m1["2:2:1"]["accel_exp_pair_acc_proxy"]
    for key in ("overall_known_sigma_f_bayes", "overall_pooled_per_h_bayes"):
        bk = bayes[key]
        assert bk["1:2:2"]["macro"] > bk["1:1:1"]["macro"] > bk["2:1:2"]["macro"] > bk["2:2:1"]["macro"], key

    # 3. 45/45 win count for 1:2:2 > 2:2:1 on M1
    wins_122_221 = sum(
        c["1:2:2"]["accel_exp_pair_acc_proxy"] > c["2:2:1"]["accel_exp_pair_acc_proxy"]
        for c in geom["cells"].values()
    )
    assert wins_122_221 == 45

    # 4. Check frozen SHA-256 manifest if present
    manifest_path = ROOT / "prediction_sha256.txt"
    if manifest_path.exists():
        for line in manifest_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            expected_hash, rel_name = line.split("  ", 1)
            actual_hash = sha256(ROOT / rel_name)
            assert actual_hash == expected_hash, f"SHA-256 mismatch for {rel_name}: {actual_hash} != {expected_hash}"
        print(f"[OK] prediction_sha256.txt verified (PREDICTION.md={sha256(ROOT / 'PREDICTION.md')})")
    else:
        print(f"[INFO] PREDICTION.md SHA-256 = {sha256(ROOT / 'PREDICTION.md')}")

    print("ALL VERIFICATION CHECKS PASSED.")


if __name__ == "__main__":
    main()
