"""Replay a finite certificate across three handoffs. Run with Python 3.10+."""

from dataclasses import dataclass
from hashlib import sha256
import json


DOMAIN = tuple(range(10))
SOURCE = tuple(ticket in {0, 1, 2, 3, 5, 6, 7, 8} for ticket in DOMAIN)


def digest(answers):
    payload = {"domain": DOMAIN, "answers": answers}
    return sha256(json.dumps(payload, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class Packet:
    source_version: str
    intervals: tuple[tuple[int, int], ...]
    exceptions: tuple[int, ...]
    witness: tuple[bool, ...]


def evaluate(packet):
    return tuple(
        any(left <= ticket <= right for left, right in packet.intervals)
        and ticket not in packet.exceptions
        for ticket in DOMAIN
    )


def check(predecessor, packet):
    if packet.source_version != digest(SOURCE):
        raise ValueError("The packet names a different task version.")
    if len(packet.witness) != len(DOMAIN) or any(type(x) is not bool for x in packet.witness):
        raise ValueError("Expected one Boolean decision for each of the ten tickets.")
    computed = evaluate(packet)
    disagreements = [
        ticket for ticket, intended, stated, observed in zip(DOMAIN, predecessor, packet.witness, computed)
        if intended != stated or stated != observed
    ]
    return (predecessor if disagreements else computed), disagreements


def main():
    version = digest(SOURCE)
    proposals = [
        ("first handoff", ((0, 8),), (4,), SOURCE, []),
        ("second handoff, exception dropped", ((0, 8),), (), tuple(x <= 8 for x in DOMAIN), [4]),
        ("second handoff, repaired", ((0, 3), (5, 8)), (), SOURCE, []),
        ("third handoff, right count", ((1, 8),), (), tuple(1 <= x <= 8 for x in DOMAIN), [0, 4]),
        ("third handoff, false witness", ((1, 8),), (), SOURCE, [0, 4]),
        ("third handoff, repaired", ((0, 9),), (4, 9), SOURCE, []),
    ]
    accepted = SOURCE
    hops = 0
    for name, intervals, exceptions, witness, expected in proposals:
        proposal = Packet(version, intervals, exceptions, witness)
        if name == "third handoff, right count":
            assert sum(evaluate(proposal)) == sum(SOURCE)
        accepted, errors = check(accepted, proposal)
        if errors != expected or accepted != SOURCE:
            raise RuntimeError(f"Incorrect verifier result for {name}")
        if errors:
            print(f"{name}: rejected at tickets {errors}")
        else:
            hops += 1
            print(f"{name}: all {len(DOMAIN)} tickets agree")
    assert hops == 3
    print(f"{hops} accepted hops. Final reconstruction matches the original on every declared ticket.")


if __name__ == "__main__":
    main()
