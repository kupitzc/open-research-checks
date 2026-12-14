"""Verify every theorem across all 7 Matrix Lean 4 modules depends ONLY on standard Lean axioms (0 sorry)."""
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALLOWED = {"propext", "Classical.choice", "Quot.sound"}

MODULES = [
    "R30ViolationCounts",
    "R31PositiveInfinity",
    "R33EntropyDimension",
    "R34LadderAndBalance",
    "R36Waveguide",
    "R37RelaysAndR25Tally",
    "R38OneTrueTheory",
]

THEOREMS = [
    # R30
    "R30ViolationCounts.R_le_D",
    "R30ViolationCounts.H_eq_two_E_add_R",
    "R30ViolationCounts.H_width_three",
    "R30ViolationCounts.w_mul_D_eq_n_mul_R",
    "R30ViolationCounts.H_gt_four_R_iff",
    "R30ViolationCounts.two_le_R_in_regime",
    "R30ViolationCounts.params_n10_w3",
    "R30ViolationCounts.alloc_feasible_in_regime",
    "R30ViolationCounts.decision_obstruction_below_H",
    "R30ViolationCounts.search_obstruction_at_H",
    "R30ViolationCounts.table2_exact",
    # R31
    "R31PositiveInfinity.one_sub_u",
    "R31PositiveInfinity.u_nonneg",
    "R31PositiveInfinity.u_lt_one",
    "R31PositiveInfinity.uInv_nonneg",
    "R31PositiveInfinity.u_strictMono",
    "R31PositiveInfinity.uInv_u",
    "R31PositiveInfinity.u_uInv",
    "R31PositiveInfinity.tendsToPosInf_iff_u_tendsToOne",
    "R31PositiveInfinity.geomPartialSum_closed_form",
    "R31PositiveInfinity.geomPartialSum_strictMono",
    "R31PositiveInfinity.geomPartialSum_not_tendsToPosInf",
    "R31PositiveInfinity.osc_exceeds_infinitely_often",
    "R31PositiveInfinity.osc_not_tendsToPosInf",
    # R33
    "R33EntropyDimension.si_five_constants_independent_iff",
    "R33EntropyDimension.smarr_ratio_bounds",
    "R33EntropyDimension.smarr_ratio_4D",
    "R33EntropyDimension.cavity_matches_bh_entropy",
    "R33EntropyDimension.cavity_energy_ratio",
    "R33EntropyDimension.cavity_energy_gt_bh_of_gt_one",
    "R33EntropyDimension.cavity_energy_lt_bh_of_lt_one",
    "R33EntropyDimension.cavity_energy_separates_from_bh",
    "R33EntropyDimension.cavity_to_bh_energy_factor",
    # R34
    "R34LadderAndBalance.ladder16_ast_valid",
    "R34LadderAndBalance.evalLadder16_eq_unrolled",
    "R34LadderAndBalance.evalLadder16_eq_spec",
    "R34LadderAndBalance.nae_gadget_equiv",
    "R34LadderAndBalance.balance_table_counts",
    "R34LadderAndBalance.pairFlat_iff_const_or_xor",
    "R34LadderAndBalance.tseitin_total_parity",
    # R36
    "R36Waveguide.four_mul_modeIndex_sq_sub_one",
    "R36Waveguide.one_knob_mode2",
    "R36Waveguide.one_knob_mode3",
    "R36Waveguide.failed_consecutive_mode_thirteen",
    "R36Waveguide.unlocked_frequency_third_mode",
    "R36Waveguide.decayRate_linearIndependent",
    "R36Waveguide.exponents_linearIndependent",
    "R36Waveguide.r36_schanuel_joint_algebraicIndependent",
    "R36Waveguide.r36_schanuel_first_three",
    "R36Waveguide.r36_schanuel_algebraic_x",
    # R37 & R25
    "R37RelaysAndR25Tally.relay_chain_preserves_every_hop",
    "R37RelaysAndR25Tally.disagreements_empty_implies_preserves",
    "R37RelaysAndR25Tally.guardedHop_preserves",
    "R37RelaysAndR25Tally.ten_ticket_replay_verified",
    "R37RelaysAndR25Tally.no_llm_contributor_self_approval",
    "R37RelaysAndR25Tally.llm_vote_preserves_human_tally",
    "R37RelaysAndR25Tally.human_vote_preserves_llm_tally",
    "R37RelaysAndR25Tally.vote_not_transferable_across_hashes",
    "R37RelaysAndR25Tally.vote_not_transferable_across_coords",
    "R37RelaysAndR25Tally.tally_zero_on_fresh_hash",
    "R37RelaysAndR25Tally.duplicate_reviewer_vote_idempotent",
    # R38
    "R38OneTrueTheory.exact_compression_iff",
    "R38OneTrueTheory.menu_refinement_surjection",
    "R38OneTrueTheory.coarsest_exact_unique_equiv",
    "R38OneTrueTheory.inaccessible_label_quotient_equiv",
    "R38OneTrueTheory.sequential_update_preserves_equiv",
    "R38OneTrueTheory.ag2_total_lines_card",
    "R38OneTrueTheory.ag2_linesThrough_card",
    "R38OneTrueTheory.ag2_two_points_unique_line",
    "R38OneTrueTheory.ag2_outsider_has_free_line",
    "R38OneTrueTheory.ag2_le_q_unique_recovery",
    "R38OneTrueTheory.ag2_deletion_changes_mask_iff",
    "R38OneTrueTheory.ag2_deletion_outcome_count",
    "R38OneTrueTheory.ag2_ambiguous_pair_at_q_plus_one",
    "R38OneTrueTheory.ag2_fiber_value_of_deletion",
    "R38OneTrueTheory.ag25_special_case",
    "R38OneTrueTheory.capacity_bound_floor",
    "R38OneTrueTheory.classical_capacity_bound_floor",
    "R38OneTrueTheory.apparent_last_tick_subluminal",
    "R38OneTrueTheory.lorentz_interval_invariant",
    "R38OneTrueTheory.twin_clocks_exact",
    "R38OneTrueTheory.planck_floor_optimal",
    "R38OneTrueTheory.grain_vs_phase_bin_double_mass",
    "R38OneTrueTheory.contradoxy_photon_identities",
    "R38OneTrueTheory.tv_bounded_expectation_diff",
    "R38OneTrueTheory.tvDist_eq_max_event",
    "R38OneTrueTheory.tv_decision_guarantee_and_excess_risk",
    "R38OneTrueTheory.tv_threshold_not_transitive",
    "R38OneTrueTheory.blackwell_postprocessing_monotone",
    "R38OneTrueTheory.anchored_menu_multihop_drift",
    "R38OneTrueTheory.unlimited_compression_counterexample",
]


def resolve_tool(name: str, env: dict) -> str:
    elan = env.get("ELAN_HOME")
    if elan:
        env["PATH"] = str(Path(elan) / "bin") + os.pathsep + env.get("PATH", "")
    exe = shutil.which(name, path=env.get("PATH"))
    if not exe:
        raise SystemExit(f"`{name}` not found on PATH (set ELAN_HOME or add elan/bin to PATH).")
    return exe


def resolve_lean_path(env: dict) -> str:
    out_lib = HERE / ".lake" / "build" / "lib" / "lean"
    pkg_dir = HERE / ".lake" / "packages"
    if pkg_dir.is_dir():
        dirs = [str(out_lib)] + sorted(
            str(p / ".lake" / "build" / "lib" / "lean")
            for p in pkg_dir.iterdir()
            if (p / ".lake" / "build" / "lib" / "lean").is_dir()
        )
        if len(dirs) > 1:
            return os.pathsep.join(dirs)
    lake = resolve_tool("lake", env)
    lp = subprocess.check_output(
        [lake, "env", "python", "-c", "import os; print(os.environ.get('LEAN_PATH', ''))"],
        cwd=str(HERE),
        env=env,
        text=True,
    ).strip()
    return f"{out_lib}{os.pathsep}{lp}" if lp else str(out_lib)


def main():
    env = os.environ.copy()
    lean = resolve_tool("lean", env)
    env["LEAN_PATH"] = resolve_lean_path(env)

    tmp = Path(tempfile.mkdtemp(prefix="matrix_axioms_"))
    try:
        check_file = tmp / "check_axioms.lean"
        lines = [f"import {m}" for m in MODULES] + [f"#print axioms {t}" for t in THEOREMS]
        check_file.write_text("\n".join(lines) + "\n", encoding="utf-8")

        out = subprocess.check_output(
            [lean, str(check_file)],
            cwd=str(HERE),
            env=env,
            text=True,
            stderr=subprocess.STDOUT,
        )
        print(out)
        assert "sorryAx" not in out, "FORBIDDEN: sorryAx detected!"
        for t in THEOREMS:
            m = re.search(rf"'{re.escape(t)}' depends on axioms: \[([^\]]*)\]", out)
            if m:
                used = {a.strip() for a in m.group(1).split(",") if a.strip()}
                extra = used - ALLOWED
                assert not extra, f"Non-standard axioms in {t}: {extra}"
            elif f"'{t}' does not depend on any axioms" in out:
                pass
            else:
                raise AssertionError(f"Missing axiom report for {t}")
        print(f"OK: all {len(THEOREMS)} theorems across {len(MODULES)} modules verified (standard axioms only, 0 sorry).")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
