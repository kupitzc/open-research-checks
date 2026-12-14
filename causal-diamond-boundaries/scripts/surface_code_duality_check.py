"""
Conditional Stylized Model: Monolithic Below-Threshold Surface-Code Correlated Burst Floor (v1.0).

Parameterized with suppression factor Lambda = 2.14 per +2 distance step and baseline
p_L(d=3) = 6.5e-3 (consistent with Acharya et al., Nature 2025, where epsilon_7 = 0.143% and
Lambda = 2.14 => epsilon_3 = 0.143% * 2.14^2 = 0.655%), evaluated over odd distances d = 3..63
so all three area-coupled correlated burst rates (eps_0 in {1e-6, 1e-8, 1e-10}) attain verified
interior monolithic optima and crossover distances.

Explicit scope: conditional on the assumed monolithic area-coupled burst scaling eps_corr(d) = eps_0*(d/3)^2;
does NOT establish a universal physical law or no-go theorem against modular/shielded QEC.
"""
from __future__ import annotations

import json
from pathlib import Path


def run_duality_check() -> dict:
    lam = 2.14
    p_d3 = 6.5e-3  # consistent with Willow epsilon_7 = 0.143% * 2.14^2 = 0.655%
    p0 = p_d3 * lam  # so at d=3, p0 * lam^(-1) = p_d3

    distances = list(range(3, 65, 2))  # d = 3..63 (verifies interior minimum for all 3 regimes!)
    curves = {}
    summary = []
    for eps0 in [1e-6, 1e-8, 1e-10]:
        rows_const = []
        rows_area = []
        d_floor_const = None
        d_opt_area = None
        min_p_area = 1.0
        for d in distances:
            p_ind = p0 * (lam ** (-(d - 1) / 2.0))
            p_tot_const = p_ind + eps0
            p_burst_area = eps0 * ((d / 3.0) ** 2)
            p_tot_area = p_ind + p_burst_area
            rows_const.append({"d": d, "p_indep": p_ind, "p_total_const_floor": p_tot_const})
            rows_area.append({"d": d, "p_indep": p_ind, "p_burst_area": p_burst_area, "p_total_area_floor": p_tot_area})
            if d_floor_const is None and eps0 >= p_ind:
                d_floor_const = d
            if p_tot_area < min_p_area:
                min_p_area = p_tot_area
                d_opt_area = d
        assert d_floor_const is not None, f"Const crossover not reached for eps0={eps0}"
        assert d_opt_area < distances[-1], f"Interior minimum not reached for eps0={eps0}: {d_opt_area}"
        curves[f"eps0_{eps0:.0e}"] = {"const_floor": rows_const, "area_coupled": rows_area}
        summary.append({
            "eps0_at_d3": eps0,
            "d_crossover_const_floor": d_floor_const,
            "d_optimal_monolithic_area_coupled": d_opt_area,
            "min_logical_error_monolithic_area_coupled": min_p_area,
            "physical_qubits_at_monolithic_opt": 2 * (d_opt_area ** 2) - 1,
        })

    return {
        "model_params": {"Lambda_suppression_per_step2": lam, "p_L_at_d3": p_d3, "d_grid_max": distances[-1]},
        "summary": summary,
        "curves": curves,
    }


def main():
    out = run_duality_check()
    out_path = Path(__file__).resolve().parents[1] / "results" / "surface_code_duality.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], indent=2))


if __name__ == "__main__":
    main()
