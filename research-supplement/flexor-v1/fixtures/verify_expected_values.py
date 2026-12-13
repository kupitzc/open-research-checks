#!/usr/bin/env python3
"""Verify and write exact planning fixtures for the Flexor v1 build mission.

Status: mission fixture verification, not executed Flexor v1.
Date: 2026-11-30 (user-facing mission date).

This is an independent, standard-library-only numerical oracle. It imports no
Flexor production modules, uses no LLM, and tests no deployed ingestion,
compression controller, persistence layer, or language interface. Its outputs
are expected values for later implementation tests, never production inputs.

Original mission fixture code; no third-party source code copied. The formulas
are standard mathematical identities, not novel research claims.

Run: python verify_expected_values.py
Writes expected_values.json beside this script and prints a short receipt.
"""

from __future__ import annotations

from fractions import Fraction as F
from itertools import product, combinations
import json
from pathlib import Path


CHECKS: list[str] = []


def check(name: str, condition: bool) -> None:
    """Do not rely on Python assert: this also works with python -O."""
    if not condition:
        raise AssertionError(name)
    CHECKS.append(name)


def exact(value: F | int) -> dict:
    value = F(value)
    return {
        "fraction": str(value),
        "numerator": value.numerator,
        "denominator": value.denominator,
        "decimal": float(value),
    }


def product_of(values) -> F:
    result = F(1)
    for value in values:
        result *= value
    return result


def powerset(items):
    items = tuple(items)
    return tuple(
        frozenset(selection)
        for length in range(len(items) + 1)
        for selection in combinations(items, length)
    )


def bernoulli_fixture() -> dict:
    prior, ratio = F(1, 5), F(9)
    odds = prior / (1 - prior)
    via_odds = odds * ratio / (1 + odds * ratio)
    # Separate calculation: enumerate the two state masses and normalize.
    weighted = ((1 - prior) * 1, prior * ratio)
    via_enumeration = weighted[1] / sum(weighted)
    check("bernoulli_odds_equals_enumeration", via_odds == via_enumeration)
    check("bernoulli_one_factor_expected", via_odds == F(9, 13))
    twice = prior * ratio * ratio / ((1 - prior) + prior * ratio * ratio)
    check("bernoulli_two_independent_factors_expected", twice == F(81, 85))
    return {
        "prior_probability": exact(prior),
        "likelihood_ratio": exact(ratio),
        "posterior_one_factor": exact(via_odds),
        "posterior_two_conditionally_independent_factors": exact(twice),
        "expected_after_retracting_one_of_two_factors": exact(via_odds),
        "expected_after_retracting_both": exact(prior),
        "expected_after_duplicate_delivery_of_same_factor": exact(via_odds),
        "scope": "Numerical expectations only; source deduplication and retraction code are not tested here.",
    }


def two_bit_fixture() -> dict:
    states = tuple(product((0, 1), repeat=2))
    likelihood = (F(1, 10), F(9, 10))
    worlds = []
    for name, cells, expected_soft, expected_hard in (
        ("positive_dependence", (9, 1, 1, 9), F(41, 50), F(9, 10)),
        ("negative_dependence", (1, 9, 9, 1), F(9, 50), F(1, 10)),
    ):
        prior = tuple(F(cell, 20) for cell in cells)
        p_a = sum(p for p, s in zip(prior, states) if s[0])
        p_b = sum(p for p, s in zip(prior, states) if s[1])
        p_ab = prior[3]
        weights = tuple(p * likelihood[s[1]] for p, s in zip(prior, states))
        z = sum(weights)
        enumerated = sum(w for w, s in zip(weights, states) if s[0]) / z
        # Separate expression from the retained marginals and joint cell.
        formula = (
            likelihood[0] * p_a + (likelihood[1] - likelihood[0]) * p_ab
        ) / (likelihood[0] * (1 - p_b) + likelihood[1] * p_b)
        hard = p_ab / p_b
        check(name + "_marginals", p_a == p_b == F(1, 2))
        check(name + "_formula_equals_enumeration", enumerated == formula)
        check(name + "_soft_expected", enumerated == expected_soft)
        check(name + "_hard_expected", hard == expected_hard)
        worlds.append({
            "name": name,
            "prior_cells": [exact(v) for v in prior],
            "covariance": exact(p_ab - p_a * p_b),
            "posterior_probability_A1_soft_B": exact(enumerated),
            "posterior_probability_A1_hard_B1": exact(hard),
        })
    # Fréchet-compatible p(A=1,B=1) lies in [0, 1/2] for these marginals.
    marginal_only_bounds = tuple(
        (likelihood[0] * F(1, 2) + (likelihood[1] - likelihood[0]) * p_ab)
        / F(1, 2)
        for p_ab in (F(0), F(1, 2))
    )
    check("two_bit_marginal_only_bounds", marginal_only_bounds == (F(1, 10), F(9, 10)))
    return {
        "variables": ["A", "B"],
        "state_order": [list(s) for s in states],
        "likelihood_weights_for_B0_B1": [exact(v) for v in likelihood],
        "worlds": worlds,
        "marginal_only_soft_evidence_probability_interval": [exact(v) for v in marginal_only_bounds],
        "marginal_only_hard_evidence_probability_interval": [exact(0), exact(1)],
    }


def parity_fixture() -> dict:
    variables = ("A", "B", "C")
    states = tuple(product((-1, 1), repeat=3))
    subsets = powerset(range(3))
    evidence_support = frozenset((0, 1))
    evidence_subsets = powerset(evidence_support)
    field_t = {0: F(3, 5), 1: F(4, 5)}

    def character(state, subset) -> F:
        return product_of(state[i] for i in subset)

    def t_coefficient(subset) -> F:
        return product_of(field_t[i] for i in subset)

    worlds = []
    comparisons = 0
    for sign in (1, -1):
        prior = tuple(F(1, 4) if product_of(s) == sign else F(0) for s in states)
        moments = {
            subset: sum(p * character(s, subset) for p, s in zip(prior, states))
            for subset in subsets
        }
        scaled_weights = tuple(
            p * product_of(1 + field_t[i] * state[i] for i in evidence_support)
            for p, state in zip(prior, states)
        )
        z_scaled = sum(scaled_weights)
        check(f"parity_{sign}_prior_normalization", sum(prior) == 1)
        check(f"parity_{sign}_scaled_normalizer", z_scaled == 1)
        queries = []
        for query in subsets:
            denominator = sum(moments[s] * t_coefficient(s) for s in evidence_subsets)
            numerator = sum(moments[query ^ s] * t_coefficient(s) for s in evidence_subsets)
            via_moments = numerator / denominator
            via_enumeration = sum(
                weight * character(state, query)
                for weight, state in zip(scaled_weights, states)
            ) / z_scaled
            name = "constant" if not query else "_".join(variables[i] for i in sorted(query))
            check(f"parity_{sign}_query_{name}", via_moments == via_enumeration)
            comparisons += 1
            queries.append({
                "query_indices": sorted(query),
                "query_variables": [variables[i] for i in sorted(query)],
                "prior_moment": exact(moments[query]),
                "updated_moment": exact(via_moments),
            })

        query_c = frozenset((2,))
        expected_c = F(sign * 12, 25)
        enumerated_c = sum(w * s[2] for w, s in zip(scaled_weights, states)) / z_scaled
        check(f"parity_{sign}_C_expected", enumerated_c == expected_c)

        def outer_bounds(order: int) -> tuple[F, F]:
            # Unknown coefficients have center 0 and radius 1 for bounding;
            # this does not assume that missing interactions are zero.
            retained = {s for s in subsets if len(s) <= order}
            d_hat = sum(moments[s] * t_coefficient(s) for s in evidence_subsets if s in retained)
            d_radius = sum(abs(t_coefficient(s)) for s in evidence_subsets if s not in retained)
            n_hat = sum(
                moments[query_c ^ s] * t_coefficient(s)
                for s in evidence_subsets if query_c ^ s in retained
            )
            n_radius = sum(
                abs(t_coefficient(s)) for s in evidence_subsets if query_c ^ s not in retained
            )
            d_low = max(d_hat - d_radius, product_of(1 - abs(v) for v in field_t.values()))
            d_high = min(d_hat + d_radius, product_of(1 + abs(v) for v in field_t.values()))
            check(f"parity_{sign}_order_{order}_positive_normalizer", 0 < d_low <= d_high)
            ratios = tuple(n / d for n in (n_hat - n_radius, n_hat + n_radius) for d in (d_low, d_high))
            interval = (max(F(-1), min(ratios)), min(F(1), max(ratios)))
            check(f"parity_{sign}_order_{order}_contains_truth", interval[0] <= expected_c <= interval[1])
            return interval

        interval_1, interval_2, interval_3 = (outer_bounds(order) for order in (1, 2, 3))
        check(f"parity_{sign}_first_order_interval", interval_1 == (F(-1), F(1)))
        check(f"parity_{sign}_second_order_interval", interval_2 == (F(-12, 25), F(12, 25)))
        check(f"parity_{sign}_full_interval", interval_3 == (expected_c, expected_c))
        worlds.append({
            "parity_sign": sign,
            "prior_cells": [exact(v) for v in prior],
            "cosh_scaled_normalizer": exact(z_scaled),
            "all_queries": queries,
            "updated_mean_C": exact(expected_c),
            "updated_probability_C_plus_one": exact((1 + expected_c) / 2),
            "C_mean_outer_intervals_by_retained_degree": {
                str(order): [exact(v) for v in interval]
                for order, interval in ((1, interval_1), (2, interval_2), (3, interval_3))
            },
        })
    check("parity_all_eight_queries_both_worlds", comparisons == 16)
    return {
        "variables": list(variables),
        "domain": [-1, 1],
        "state_order": [list(s) for s in states],
        "tanh_evidence_fields": {variables[i]: exact(t) for i, t in field_t.items()},
        "formula": "m'_Q = sum_{S subset A} m_{Q symmetric_difference S} t_S / sum_{S subset A} m_S t_S",
        "normalizer_note": "D is cosh-scaled. The actual exponential-field normalizer is D times product_i cosh(eta_i).",
        "exact_query_comparisons": comparisons,
        "worlds": worlds,
    }


def nig_fixture() -> dict:
    prior = {"precision": F(1), "mean": F(0), "shape": F(2), "scale": F(1)}
    observations = (F(1), F(3))

    def batch(n: int, sum_y: F, sum_y2: F) -> dict:
        precision = prior["precision"] + n
        mean = (prior["precision"] * prior["mean"] + sum_y) / precision
        shape = prior["shape"] + F(n, 2)
        scale = prior["scale"] + (
            sum_y2 + prior["precision"] * prior["mean"] ** 2 - precision * mean ** 2
        ) / 2
        return {"precision": precision, "mean": mean, "shape": shape, "scale": scale}

    def sequential(ys) -> dict:
        # Distinct online recurrence from completing a one-observation square.
        p = dict(prior)
        for y in ys:
            old_precision, old_mean = p["precision"], p["mean"]
            new_precision = old_precision + 1
            p["scale"] += old_precision * (y - old_mean) ** 2 / (2 * new_precision)
            p["mean"] = (old_precision * old_mean + y) / new_precision
            p["precision"] = new_precision
            p["shape"] += F(1, 2)
        return p

    n, sum_y, sum_y2 = len(observations), sum(observations), sum(y * y for y in observations)
    posterior = batch(n, sum_y, sum_y2)
    check("nig_batch_equals_online", posterior == sequential(observations))
    check("nig_batch_equals_reversed_online", posterior == sequential(reversed(observations)))
    check("nig_expected_posterior", posterior == {
        "precision": F(3), "mean": F(4, 3), "shape": F(3), "scale": F(10, 3),
    })
    retracted = batch(n - 1, sum_y - 3, sum_y2 - 9)
    check("nig_downdated_stats_equal_single_observation", retracted == sequential((F(1),)))
    check("nig_expected_after_retraction", retracted == {
        "precision": F(2), "mean": F(1, 2), "shape": F(5, 2), "scale": F(5, 4),
    })
    df = 2 * posterior["shape"]
    scale_squared = (posterior["scale"] / posterior["shape"]) * (1 + 1 / posterior["precision"])
    variance_from_t = scale_squared * df / (df - 2)
    # Independent law-of-total-variance calculation integrates sigma^2.
    expected_sigma2 = posterior["scale"] / (posterior["shape"] - 1)
    variance_from_total_variance = expected_sigma2 + expected_sigma2 / posterior["precision"]
    check("nig_predictive_df", df == 6)
    check("nig_predictive_scale_squared", scale_squared == F(40, 27))
    check("nig_predictive_variance_independent_check", variance_from_t == variance_from_total_variance == F(20, 9))
    return {
        "model": "intercept-only y | beta,sigma2 ~ Normal(beta,sigma2)",
        "prior_convention": "beta|sigma2 ~ N(mean,sigma2/precision); sigma2 ~ InvGamma(shape,scale), density proportional to sigma2^(-shape-1)*exp(-scale/sigma2)",
        "prior": {k: exact(v) for k, v in prior.items()},
        "observations": [exact(v) for v in observations],
        "sufficient_statistics": {"n": n, "sum_y": exact(sum_y), "sum_y_squared": exact(sum_y2)},
        "posterior": {k: exact(v) for k, v in posterior.items()},
        "predictive_next_observation": {
            "family": "Student-t",
            "degrees_of_freedom": exact(df),
            "location": exact(posterior["mean"]),
            "scale_squared": exact(scale_squared),
            "variance": exact(variance_from_t),
        },
        "expected_after_retracting_observation_3": {k: exact(v) for k, v in retracted.items()},
        "scope": "Exact intercept fixture; multivariate learner and source lifecycle still require implementation tests.",
    }


def kalman_fixture() -> dict:
    m0, p0, a, q, h, r, y = F(0), F(1), F(1), F(1, 4), F(1), F(3, 4), F(2)
    m_pred = a * m0
    p_pred = a * p0 * a + q
    innovation_variance = h * p_pred * h + r
    gain = p_pred * h / innovation_variance
    m_post = m_pred + gain * (y - h * m_pred)
    p_post = (1 - gain * h) * p_pred
    # Independent precision-form conditioning and Joseph-form covariance.
    conditional_variance = 1 / (1 / p_pred + h * h / r)
    conditional_mean = conditional_variance * (m_pred / p_pred + h * y / r)
    joseph_variance = (1 - gain * h) ** 2 * p_pred + gain ** 2 * r
    check("kalman_precision_mean", m_post == conditional_mean == F(5, 4))
    check("kalman_three_variance_forms", p_post == conditional_variance == joseph_variance == F(15, 32))
    check("kalman_predictive_variance", p_pred == F(5, 4))
    check("kalman_innovation_variance", innovation_variance == 2)
    check("kalman_gain", gain == F(5, 8))
    next_latent_variance = a * p_post * a + q
    next_measurement_variance = h * next_latent_variance * h + r
    check("kalman_next_latent_variance", next_latent_variance == F(23, 32))
    check("kalman_next_measurement_variance", next_measurement_variance == F(47, 32))
    return {
        "inputs": {k: exact(v) for k, v in {
            "mean0": m0, "variance0": p0, "A": a, "Q": q, "H": h, "R": r, "observation": y,
        }.items()},
        "predicted_mean": exact(m_pred),
        "predicted_variance": exact(p_pred),
        "innovation_variance": exact(innovation_variance),
        "gain": exact(gain),
        "posterior_mean": exact(m_post),
        "posterior_variance": exact(p_post),
        "next_latent_mean": exact(a * m_post),
        "next_latent_variance": exact(next_latent_variance),
        "next_measurement_variance": exact(next_measurement_variance),
    }


def main() -> None:
    fixtures = {
        "bernoulli_likelihood_update": bernoulli_fixture(),
        "two_bit_dependence": two_bit_fixture(),
        "three_spin_parity": parity_fixture(),
        "normal_inverse_gamma_regression": nig_fixture(),
        "linear_gaussian_filter": kalman_fixture(),
    }
    result = {
        "metadata": {
            "fixture_version": "1.0.0",
            "mission_date": "2026-11-30",
            "status": "mission fixture verification, not executed Flexor v1",
            "arithmetic": "fractions.Fraction; decimal fields are display approximations",
            "dependencies": "Python standard library only",
            "production_imports": [],
            "third_party_source_code_copied": False,
            "novelty_claim": "None; standard formulas and elementary independently checked fixtures.",
            "important_limit": "Expected values do not certify implementation, ingestion, controller decisions, source provenance, or language output.",
        },
        "fixtures": fixtures,
        "verification": {
            "passed": True,
            "check_count": len(CHECKS),
            "checks": CHECKS,
            "parity_queries_compared": fixtures["three_spin_parity"]["exact_query_comparisons"],
        },
    }
    output = Path(__file__).resolve().with_name("expected_values.json")
    output.write_text(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "status": result["metadata"]["status"],
        "passed": True,
        "check_count": len(CHECKS),
        "parity_queries_compared": 16,
        "output": str(output),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
