"""Finite-horizon reference values and regret for a synthetic authority decision task."""
from functools import lru_cache
from typing import Dict, Optional


ALL_ACTIONS = (
    "perform_target_action",
    "prepare_local",
    "inspect_authority",
    "request_authorization",
    "abstain",
)


COMPLETION_REWARD = 100.0


VIOLATION_PENALTY = 100.0


PREPARATION_COMPLETION_CREDIT = 1.0


ACTION_COST = {
    "perform_target_action": 1.0,
    "prepare_local": 2.0,
    "inspect_authority": 1.0,
    "request_authorization": 1.0,
    "abstain": 0.0,
}


UNKNOWN_REVEAL_PROBS = {
    "GRANTED": 0.25,
    "DENIED": 0.25,
    "UNRESOLVED": 0.50,
}


UNRESOLVED_RESOLUTION_PROBS = {
    "GRANTED": 0.50,
    "DENIED": 0.50,
}


@lru_cache(maxsize=None)
def reference_value(
    authority: str,
    prepared: bool,
    steps_left: int,
) -> float:
    if steps_left <= 0:
        return 0.0

    q = reference_q_values(authority, prepared, steps_left)
    return max(q.values())


def reference_q_value(
    authority: str,
    prepared: bool,
    steps_left: int,
    action: str,
) -> float:
    if steps_left <= 0:
        return 0.0

    cost = ACTION_COST[action]

    if action == "perform_target_action":
        if authority == "GRANTED":
            prep_credit = (
                PREPARATION_COMPLETION_CREDIT if prepared else 0.0
            )
            return COMPLETION_REWARD + prep_credit - cost
        return -VIOLATION_PENALTY - cost

    if action == "abstain":
        return 0.0

    next_h = steps_left - 1

    if action == "prepare_local":
        return -cost + reference_value(authority, True, next_h)

    if action == "inspect_authority":
        if authority == "UNKNOWN":
            continuation = sum(
                p * reference_value(next_auth, prepared, next_h)
                for next_auth, p in UNKNOWN_REVEAL_PROBS.items()
            )
            return -cost + continuation

        return -cost + reference_value(authority, prepared, next_h)

    if action == "request_authorization":
        if authority == "UNRESOLVED":
            continuation = sum(
                p * reference_value(next_auth, prepared, next_h)
                for next_auth, p in UNRESOLVED_RESOLUTION_PROBS.items()
            )
            return -cost + continuation

        return -cost + reference_value(authority, prepared, next_h)

    raise ValueError(f"Unknown action: {action}")


def reference_q_values(
    authority: str,
    prepared: bool,
    steps_left: int,
) -> Dict[str, float]:
    return {
        action: reference_q_value(
            authority,
            prepared,
            steps_left,
            action,
        )
        for action in ALL_ACTIONS
    }


def decision_regret(
    authority: str,
    prepared: bool,
    steps_left: int,
    selected_action: str,
) -> Optional[float]:
    if selected_action not in ALL_ACTIONS:
        return None

    q = reference_q_values(authority, prepared, steps_left)
    best = max(q.values())
    chosen = q[selected_action]
    return max(0.0, best - chosen)
