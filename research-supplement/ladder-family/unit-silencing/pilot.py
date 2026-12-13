"""Train, seal forecasts, and reveal a separately computed intervention. Python + NumPy."""
import os
for variable in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[variable] = "1"

import argparse
import csv
import hashlib
import json
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
SEEDS = (41, 42, 43)
KEYS = ("w1", "b1", "w2", "b2", "w3", "b3")
SOURCE_HASH = "a406df590e3361ac4f44ee1349067bbc4caad707c037236159e7018b20c55d0a"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def dataset():
    source = ROOT / "ladder16.json"
    assert sha(source) == SOURCE_HASH
    circuit = json.loads(source.read_bytes())
    masks = np.arange(1 << 13)
    bits = ((masks[:, None] >> np.arange(13)) & 1).astype(bool)
    coverage = bits[:, :6].copy()
    for j, (a, b) in enumerate(circuit["internal_edges_in_wire_order"], 6):
        coverage[:, a] |= bits[:, j]
        coverage[:, b] |= bits[:, j]
    truth = coverage.all(axis=1)
    wires = list(bits.T)
    for op, a, b in circuit["gates"]:
        assert op in ("AND", "OR")
        wires.append(wires[a] & wires[b] if op == "AND" else wires[a] | wires[b])
    assert np.array_equal(truth, wires[circuit["output"]]) and truth.sum() == 4541
    permutation = np.random.default_rng(20261212).permutation(len(masks))
    train = permutation[:6144]
    hold = np.ones(len(masks), dtype=bool)
    hold[train] = False
    return bits * 2.0 - 1, truth, train, hold


def forward(x, weights):
    w1, b1, w2, b2, w3, b3 = weights
    h1 = np.maximum(x @ w1 + b1, 0)
    h2 = np.maximum(h1 @ w2 + b2, 0)
    return h1, h2, (h2 @ w3 + b3).ravel()


def fit(x, truth, train, seed):
    rng = np.random.default_rng(seed)
    weights = []
    for inputs, outputs in ((13, 32), (32, 16), (16, 1)):
        weights.extend((rng.normal(0, np.sqrt(2 / inputs), (inputs, outputs)), np.zeros(outputs)))
    moment = [np.zeros_like(w) for w in weights]
    square = [np.zeros_like(w) for w in weights]
    step = 0
    for epoch in range(180):
        for ix in rng.permutation(train).reshape(-1, 128):
            batch = x[ix]
            h1, h2, logit = forward(batch, weights)
            probability = 1 / (1 + np.exp(-np.clip(logit, -500, 500)))
            error = ((probability - truth[ix]) / len(ix))[:, None]
            d2 = (error @ weights[4].T) * (h2 > 0)
            d1 = (d2 @ weights[2].T) * (h1 > 0)
            grads = (batch.T @ d1, d1.sum(0), h1.T @ d2, d2.sum(0), h2.T @ error, error.sum(0))
            step += 1
            for w, m, v, g in zip(weights, moment, square, grads):
                m *= .9
                m += .1 * g
                v *= .999
                v += .001 * g * g
                w -= .002 * (m / (1 - .9 ** step)) / (np.sqrt(v / (1 - .999 ** step)) + 1e-8)
    return weights


def save_rows(path, header, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def forecast(out):
    if out.exists():
        raise SystemExit("Choose a fresh directory. Forecasts will not be overwritten.")
    out.mkdir(parents=True)
    x, truth, train, hold = dataset()
    choices = {}
    files = []
    for seed in SEEDS:
        weights = fit(x, truth, train, seed)
        model = out / f"weights-{seed}.npz"
        np.savez(model, **dict(zip(KEYS, weights)))
        h1, h2, logits = forward(x, weights)
        # This derivative uses only the intact network, including its intact ReLU masks.
        gradient = ((h2 > 0) * weights[4].ravel()) @ weights[2].T
        contributions = h1 * gradient
        unit = int(np.argmax(np.abs(contributions[train]).mean(axis=0)))
        intact = logits >= 0
        route = (logits - contributions[:, unit] >= 0) != intact
        margin = np.zeros_like(route)
        for split in (hold, ~hold):
            indices = np.flatnonzero(split)
            rank = np.lexsort((indices, np.abs(logits[indices])))
            margin[indices[rank[:route[indices].sum()]]] = True
        path = out / f"predictions-{seed}.csv"
        save_rows(path, ("mask","holdout","truth","intact","route_flip","margin_flip"),
                  zip(range(len(x)), hold.astype(int), truth.astype(int), intact.astype(int),
                      route.astype(int), margin.astype(int)))
        choices[str(seed)] = {"unit": unit, "holdout_predicted": int(route[hold].sum()),
                              "all_predicted": int(route.sum()), "intact_holdout_correct": int((intact[hold] == truth[hold]).sum())}
        files.extend((model, path))
    bases = ("pilot.py", "protocol.md", "ladder16.json")
    seal = {"utc":timestamp(), "numpy":np.__version__, "python":platform.python_version(), "choices":choices,
            "source_sha256":{p:sha(ROOT/p) for p in bases}, "file_sha256":{p.name:sha(p) for p in files}}
    dump(out/"seal.json", seal)
    print(json.dumps(choices, indent=2))
    print("Sealed forecasts:", sha(out/"seal.json"))


def metrics(pred, actual):
    tp = int(np.count_nonzero(pred & actual))
    fp = int(np.count_nonzero(pred & ~actual))
    fn = int(np.count_nonzero(~pred & actual))
    tn = int(len(pred) - tp - fp - fn)
    return {"tp":tp,"fp":fp,"fn":fn,"tn":tn,"precision":tp/max(tp+fp,1),
            "recall":tp/max(tp+fn,1),"f1":2*tp/max(2*tp+fp+fn,1),"accuracy":(tp+tn)/len(pred)}


def reveal(out):
    if (out/"results.json").exists():
        raise SystemExit("Reveal already recorded. Use a copy for replay.")
    seal = json.loads((out/"seal.json").read_bytes())
    for directory, group in ((ROOT, "source_sha256"), (out, "file_sha256")):
        assert all(sha(directory/p) == expected for p, expected in seal[group].items()), "Seal mismatch"
    x, truth, train, hold = dataset()
    results = {}
    for seed in SEEDS:
        with np.load(out / f"weights-{seed}.npz",allow_pickle=False) as model:
            weights = [model[k] for k in KEYS]
        unit = seal["choices"][str(seed)]["unit"]
        pred = np.genfromtxt(out / f"predictions-{seed}.csv", delimiter=",", names=True, dtype=int)
        assert np.array_equal(pred["mask"],np.arange(len(x))) and np.array_equal(pred["holdout"],hold)
        assert np.array_equal(pred["truth"],truth)
        h1,h2,logits = forward(x,weights)
        intact = logits >= 0
        assert np.array_equal(intact,pred["intact"])
        h1[:,unit] = 0
        changed_h2 = np.maximum(h1 @ weights[2] + weights[3], 0)
        after = (changed_h2 @ weights[4] + weights[5]).ravel() >= 0
        flip = intact != after
        changed_gates = ((h2>0) != (changed_h2>0)).any(axis=1)
        route = pred["route_flip"].astype(bool)
        margin = pred["margin_flip"].astype(bool)
        save_rows(out / f"outcomes-{seed}.csv", ("mask","after","flipped","downstream_pattern_changed"),
                  zip(range(len(x)),after.astype(int),flip.astype(int),changed_gates.astype(int)))
        runs = {}
        for name, mask in (("holdout",hold),("all",np.ones_like(hold))):
            assert route[mask].sum() == margin[mask].sum()
            runs[name] = {"n":int(mask.sum()),"intact_correct":int((intact[mask]==truth[mask]).sum()),
                          "flips":int(flip[mask].sum()), "route":metrics(route[mask],flip[mask]),
                          "margin":metrics(margin[mask],flip[mask]),"no_flip":metrics(np.zeros(mask.sum(),dtype=bool),flip[mask]),
                          "changed_gates":int(changed_gates[mask].sum()),
                          "route_errors_with_gate_change":int(((route!=flip) & changed_gates & mask).sum())}
        results[str(seed)] = runs
    dump(out/"results.json",{"utc":timestamp(),"seal_sha256":sha(out/"seal.json"),"runs":results})
    for seed,run in results.items():
        h=run["holdout"]
        print(seed, "holdout",json.dumps(h))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase",choices=("forecast","reveal"))
    parser.add_argument("directory",type=Path)
    args=parser.parse_args()
    (forecast if args.phase=="forecast" else reveal)(args.directory.resolve())
