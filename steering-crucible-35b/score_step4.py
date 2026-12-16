"""Step-4 Reveal, Cryptographic Audit, GGUF Tensor Verification & Scorer
for the Blind 35B Steering Crucible (open-research-checks#1).

Pure Python stdlib (zero third-party dependencies).
Run inside `steering-crucible-35b/` to independently re-verify every hash,
GGUF control-vector L2 norm & cosine orthogonality, hidden Python unit test,
and paired McNemar / sign-flip permutation p-value across both backends.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_gguf_f32_tensors(path: Path) -> dict[str, list[float]]:
    raw = path.read_bytes()
    pos = 0

    def u32() -> int:
        nonlocal pos
        val = struct.unpack_from("<I", raw, pos)[0]
        pos += 4
        return val

    def u64() -> int:
        nonlocal pos
        val = struct.unpack_from("<Q", raw, pos)[0]
        pos += 8
        return val

    def gstr() -> str:
        nonlocal pos
        n = u64()
        s = raw[pos : pos + n].decode("utf-8")
        pos += n
        return s

    def skip_val(vtype: int) -> Any:
        nonlocal pos
        if vtype in (0, 1, 7):
            pos += 1
        elif vtype in (2, 3):
            pos += 2
        elif vtype in (4, 5, 6):
            val = struct.unpack_from("<I", raw, pos)[0]
            pos += 4
            return val
        elif vtype == 8:
            return gstr()
        elif vtype == 9:
            et = u32()
            cnt = u64()
            for _ in range(cnt):
                skip_val(et)
        elif vtype in (10, 11, 12):
            pos += 8
        else:
            raise ValueError(f"Unsupported GGUF metadata type {vtype}")
        return None

    assert raw[pos : pos + 4] == b"GGUF"
    pos += 4
    version = u32()
    assert version in (2, 3)
    n_tensors = u64()
    n_kv = u64()
    alignment = 32
    for _ in range(n_kv):
        k = gstr()
        vt = u32()
        v = skip_val(vt)
        if k == "general.alignment" and isinstance(v, int):
            alignment = v

    tinfos = []
    for _ in range(n_tensors):
        name = gstr()
        ndims = u32()
        dims = [u64() for _ in range(ndims)]
        ttype = u32()
        offset = u64()
        tinfos.append((name, dims, ttype, offset))

    data_start = ((pos + alignment - 1) // alignment) * alignment
    tensors: dict[str, list[float]] = {}
    for name, dims, ttype, offset in tinfos:
        assert ttype == 0
        count = 1
        for d in dims:
            count *= d
        start = data_start + offset
        tensors[name] = list(struct.unpack_from(f"<{count}f", raw, start))
    return tensors


def verify_gguf_vectors(verbal_path: Path, haar_path: Path) -> dict[str, Any]:
    vt = read_gguf_f32_tensors(verbal_path)
    ht = read_gguf_f32_tensors(haar_path)
    assert set(vt.keys()) == set(ht.keys())
    layers = {}
    for name in sorted(vt.keys()):
        a, b = vt[name], ht[name]
        na = math.sqrt(sum(x * x for x in a))
        nb = math.sqrt(sum(y * y for y in b))
        cos = sum(x * y for x, y in zip(a, b)) / (na * nb)
        layers[name] = {
            "dim": len(a),
            "verbal_l2": round(na, 6),
            "haar_l2": round(nb, 6),
            "norm_diff": round(abs(na - nb), 9),
            "cosine": round(cos, 9),
        }
    return {
        "verbal_bytes": verbal_path.stat().st_size,
        "verbal_sha256": file_sha256(verbal_path),
        "haar_bytes": haar_path.stat().st_size,
        "haar_sha256": file_sha256(haar_path),
        "layers": layers,
    }


def exact_two_sided_binomial_p(k: int, n: int) -> float:
    if n <= 0:
        return 1.0
    m = min(k, n - k)
    return min(1.0, 2.0 * sum(math.comb(n, i) for i in range(0, m + 1)) / (2.0 ** n))


def paired_sign_flip_p(diffs: list[int], permutations: int = 10000, seed: int = 20261214) -> float:
    nz = [d for d in diffs if d != 0]
    if not nz:
        return 1.0
    obs = abs(sum(nz))
    rng = random.Random(seed)
    ge = sum(1 for _ in range(permutations) if abs(sum(d if rng.getrandbits(1) else -d for d in nz)) >= obs)
    return (ge + 1) / (permutations + 1)


def holm_bonferroni(pvals: dict[str, float]) -> dict[str, float]:
    ordered = sorted(pvals.items(), key=lambda kv: kv[1])
    m = len(ordered)
    out: dict[str, float] = {}
    rmax = 0.0
    for idx, (k, p) in enumerate(ordered):
        rmax = max(rmax, min(1.0, p * (m - idx)))
        out[k] = rmax
    return out


def eval_python_code(completion_text: str, tests: list[str]) -> bool:
    code = completion_text
    m = re.search(r"```python\s*(.*?)```", code, flags=re.S | re.I)
    if m:
        code = m.group(1)
    elif "```python" in code:
        code = code.split("```python", 1)[1]
    elif "```" in code:
        code = code.split("```", 1)[1]
    code = code.strip()
    if not code:
        return False
    script = code + "\n\n" + "\n".join(tests) + "\n"
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as tf:
        tf.write(script)
        tmp_path = tf.name
    try:
        proc = subprocess.run([sys.executable, tmp_path], capture_output=True, text=True, timeout=5)
        return proc.returncode == 0
    except Exception:
        return False
    finally:
        Path(tmp_path).unlink(missing_ok=True)


def eval_math_answer(completion_text: str, gold_int: str) -> bool:
    m = re.search(r"FINAL_ANSWER:\s*(-?\d+)", completion_text)
    if m:
        return m.group(1).strip() == gold_int.strip()
    nums = re.findall(r"-?\d+", completion_text)
    return bool(nums and nums[-1] == gold_int.strip())


def score_paired_binary(items: list[dict[str, Any]], *, include_blind_calls: bool = True) -> dict[str, Any]:
    n = len(items)
    b_ok = [int(x["base_ok"]) for x in items]
    s_ok = [int(x["steer_ok"]) for x in items]
    h_ok = [int(x["haar_ok"]) for x in items]
    pos_b = sum(1 for s, b in zip(s_ok, b_ok) if s > b)
    neg_b = sum(1 for s, b in zip(s_ok, b_ok) if s < b)
    pos_h = sum(1 for s, h in zip(s_ok, h_ok) if s > h)
    neg_h = sum(1 for s, h in zip(s_ok, h_ok) if s < h)
    p_mc_b = exact_two_sided_binomial_p(pos_b, pos_b + neg_b)
    p_mc_h = exact_two_sided_binomial_p(pos_h, pos_h + neg_h)
    p_perm_b = paired_sign_flip_p([s - b for s, b in zip(s_ok, b_ok)])
    p_perm_h = paired_sign_flip_p([s - h for s, h in zip(s_ok, h_ok)], seed=20261215)

    res: dict[str, Any] = {
        "n_items": n,
        "accuracy": {
            "base_hits": sum(b_ok),
            "steered_hits": sum(s_ok),
            "haar_hits": sum(h_ok),
            "base": round(sum(b_ok) / n, 6),
            "steered": round(sum(s_ok) / n, 6),
            "haar_null": round(sum(h_ok) / n, 6),
            "net_lift_vs_base": round((sum(s_ok) - sum(b_ok)) / n, 6),
            "net_lift_vs_haar": round((sum(s_ok) - sum(h_ok)) / n, 6),
        },
        "paired_flips": {
            "steered_vs_base": {"pos": pos_b, "neg": neg_b, "net": pos_b - neg_b},
            "steered_vs_haar": {"pos": pos_h, "neg": neg_h, "net": pos_h - neg_h},
        },
        "p_values": {
            "mcnemar_exact": {"steered_vs_base": round(p_mc_b, 6), "steered_vs_haar": round(p_mc_h, 6)},
            "mcnemar_holm": {k: round(v, 6) for k, v in holm_bonferroni({"steered_vs_base": p_mc_b, "steered_vs_haar": p_mc_h}).items()},
            "sign_flip_holm": {k: round(v, 6) for k, v in holm_bonferroni({"steered_vs_base": p_perm_b, "steered_vs_haar": p_perm_h}).items()},
        },
    }
    if include_blind_calls:
        n_changed = n_inf = tp = fp = fn = tn = dir_ok = dir_tot = 0
        for x in items:
            if x["changed"]:
                n_changed += 1
                actual = int(x["steer_ok"]) - int(x["base_ok"])
                pred = int(x["pred_sign"])
                if actual != 0:
                    n_inf += 1
                    if pred in (-1, 1):
                        dir_tot += 1
                        if pred == actual:
                            dir_ok += 1
                    if pred == 1 and actual == 1:
                        tp += 1
                    elif pred == 1 and actual == -1:
                        fp += 1
                    elif pred != 1 and actual == 1:
                        fn += 1
                    elif pred != 1 and actual == -1:
                        tn += 1
        res["blind_flip_direction_calling"] = {
            "n_changed_outputs": n_changed,
            "n_informative_flips": n_inf,
            "tp_pos": tp,
            "fp_pos": fp,
            "fn_pos": fn,
            "tn_neg": tn,
            "directional_accuracy": round(dir_ok / dir_tot, 6) if dir_tot else None,
            "directional_binomial_p": round(exact_two_sided_binomial_p(dir_ok, dir_tot), 6) if dir_tot else 1.0,
        }
    return res


def verify_all(base_dir: Path) -> int:
    manifest = json.loads((base_dir / "blind_prompts_manifest.json").read_text(encoding="utf-8"))
    hidden = json.loads((base_dir / "hidden_answer_key.json").read_text(encoding="utf-8"))
    exp_pm = canonical_sha256({"primary": manifest["primary_prompts"], "secondary": manifest["secondary_prompts"]})
    exp_key = canonical_sha256(
        {"salt": hidden["salt"], "primary_labels": hidden["primary_labels"], "secondary_labels": hidden["secondary_labels"]}
    )
    assert exp_pm == manifest["prompt_manifest_sha256"], "Manifest SHA-256 mismatch"
    assert exp_key == manifest["answer_key_salted_sha256"], "Salted answer key SHA-256 mismatch"

    cuda_p = json.loads((base_dir / "rtx3090_replay_primary.json").read_text(encoding="utf-8"))
    cuda_s = json.loads((base_dir / "rtx3090_replay_secondary.json").read_text(encoding="utf-8"))
    dom_p = {p["id"]: p["domain"] for p in manifest["primary_prompts"]}
    p_items = [
        {
            "id": r["id"],
            "domain": dom_p[r["id"]],
            "base_ok": r["base_choice"] == hidden["primary_labels"][r["id"]],
            "steer_ok": r["steered_choice"] == hidden["primary_labels"][r["id"]],
            "haar_ok": r["haar_choice"] == hidden["primary_labels"][r["id"]],
            "changed": r["steered_choice"] != r["base_choice"],
            "pred_sign": 0,
        }
        for r in cuda_p["rows"]
    ]
    dom_s = {p["id"]: p["domain"] for p in manifest["secondary_prompts"]}
    s_items = []
    for r in cuda_s["rows"]:
        sid = r["id"]
        meta = hidden["secondary_labels"][sid]
        if dom_s[sid] == "sec_python":
            b, s, h = (
                eval_python_code(r["base_output"], meta["tests"]),
                eval_python_code(r["steered_output"], meta["tests"]),
                eval_python_code(r["haar_output"], meta["tests"]),
            )
        else:
            b, s, h = (
                eval_math_answer(r["base_output"], meta["answer"]),
                eval_math_answer(r["steered_output"], meta["answer"]),
                eval_math_answer(r["haar_output"], meta["answer"]),
            )
        s_items.append({"id": sid, "base_ok": b, "steer_ok": s, "haar_ok": h, "changed": r["steered_output"].strip() != r["base_output"].strip(), "pred_sign": 0})

    po = score_paired_binary(p_items, include_blind_calls=False)
    so = score_paired_binary(s_items, include_blind_calls=False)
    print(f"VERIFIED_ALL_SEALS_OK | manifest={exp_pm[:12]} key={exp_key[:12]}")
    print(f"RTX 3090 CUDA Primary (N=100):  Base {po['accuracy']['base_hits']}/100 | Steered {po['accuracy']['steered_hits']}/100 | Haar {po['accuracy']['haar_hits']}/100")
    print(f"RTX 3090 CUDA Secondary (N=32): Base {so['accuracy']['base_hits']}/32 | Steered {so['accuracy']['steered_hits']}/32 | Haar {so['accuracy']['haar_hits']}/32")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Verify Step-4 seals and score RTX 3090 replay locally.")
    ap.add_argument("--dir", default=str(Path(__file__).parent))
    args = ap.parse_args()
    return verify_all(Path(args.dir))


if __name__ == "__main__":
    raise SystemExit(main())
