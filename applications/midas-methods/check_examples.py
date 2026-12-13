"""Compute the invented censoring and single-metric decision examples in the README."""

import math
from fractions import Fraction
from statistics import mean


def at_budget_cap(differences_pp, *, evidence_ok):
    if not evidence_ok:
        return "BLOCKED_INTEGRITY", None, None
    if not differences_pp:
        raise ValueError("A decision requires a nonempty set of possible differences.")
    n = len(differences_pp)
    p_acceptable = Fraction(sum(delta >= -2 for delta in differences_pp), n)
    p_gain = Fraction(sum(delta > 1 for delta in differences_pp), n)
    threshold = Fraction(19, 20)
    if p_acceptable >= threshold:
        return "PASS", p_acceptable, p_gain
    if 1 - p_acceptable >= threshold:
        return "BLOCK", p_acceptable, p_gain
    return "INCONCLUSIVE", p_acceptable, p_gain


def main():
    completed = [2, 4, 6]
    cap = 8
    log_location, log_scale = math.log(8), 1
    tail_probability = math.erfc((math.log(cap) - log_location) / (log_scale * math.sqrt(2))) / 2
    censoring = mean(completed), mean([*completed, cap]), mean([*completed, 12]), tail_probability
    if censoring != (4, 5, 6, 0.5):
        raise ValueError(f"Censoring example changed: {censoring}")
    print("Completed-only mean, all-trial lower bound, possible mean, model tail:", *censoring)

    cases = [
        ([-2] * 19 + [-4], True, ("PASS", Fraction(19, 20), 0)),
        ([2] * 12 + [-3] * 8, True, ("INCONCLUSIVE", Fraction(12, 20), Fraction(12, 20))),
        ([-3] * 19 + [0], True, ("BLOCK", Fraction(1, 20), 0)),
        ([], False, ("BLOCKED_INTEGRITY", None, None)),
    ]
    for differences, evidence_ok, expected in cases:
        result = at_budget_cap(differences, evidence_ok=evidence_ok)
        if result != expected:
            raise ValueError(f"Decision example changed: {result}")
        print(*result)


if __name__ == "__main__":
    main()
