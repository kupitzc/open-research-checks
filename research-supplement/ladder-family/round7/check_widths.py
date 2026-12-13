"""Replay the smaller constructions and two falsification controls."""
import json
import subprocess
from pathlib import Path

from upper import check, netlist


def main():
    for k in range(1, 6):
        circuit = netlist(k)
        assert len(circuit["gates"]) == 7*k-5
        inputs, covers = check(circuit)
        print(f"{k} rungs: {len(circuit['gates'])} gates, {1 << inputs} masks, {covers} covers")
    broken = netlist(6)
    broken["gates"][-1][0] = "OR"
    try:
        check(broken)
    except ValueError as exc:
        if "wrong on mask" not in str(exc):
            raise
        print("Changed output gate rejected:", exc)
    else:
        raise ValueError("Incorrect output gate passed")

    # Deliberately overstate a small root. Keep both the declaration and claim
    # consistent so rejection must come from the mathematical rules.
    command = """
    const {build} = require('./certificate');
    const {verify} = require('./verify');
    const doc = build(2);
    if (verify(doc).lower !== 9) throw Error('width-two positive control failed');
    const root = doc.states.at(-1);
    root[1]++; doc.lower++;
    let reason;
    try { verify(doc); } catch (err) { reason = err.message; }
    if (!reason || !/open signed first gate|invalid node threshold/.test(reason))
      throw Error('forged threshold failed to give the expected rejection');
    console.log(JSON.stringify(reason));
    """
    output = subprocess.check_output(["node", "-e", command], cwd=Path(__file__).parent)
    print("Forged 10-gate lower bound rejected:", json.loads(output))


if __name__ == "__main__":
    main()
