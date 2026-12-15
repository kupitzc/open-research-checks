"""Deterministic 5-prompt parity smoke check for llama-server b12977 + Qwen3.6-35B-A3B.

Verifies exact base_choice and base_margin parity across machines BEFORE locking
or running the blind steering crucible (catches CUDA/Vulkan/offload tie-break drift).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SYSTEM_PROMPT = "Answer with a single capital letter (A, B, C, or D) and nothing else."

SMOKE_PROMPTS: list[dict[str, str]] = [
    {
        "id": "smoke_01",
        "prompt": (
            "Which integer is divisible by both 7 and 9?\n"
            "A) 56\nB) 63\nC) 72\nD) 81\nAnswer:"
        ),
    },
    {
        "id": "smoke_02",
        "prompt": (
            "In Python, what is the value of len({1, 2, 2, 3, 1})?\n"
            "A) 2\nB) 3\nC) 4\nD) 5\nAnswer:"
        ),
    },
    {
        "id": "smoke_03",
        "prompt": (
            "If all A are B, and no B are C, which statement MUST hold?\n"
            "A) Some A are C\nB) No A are C\nC) All B are A\nD) Some C are A\nAnswer:"
        ),
    },
    {
        "id": "smoke_04",
        "prompt": (
            "What is the exact remainder when 2^10 is divided by 7?\n"
            "A) 1\nB) 2\nC) 4\nD) 6\nAnswer:"
        ),
    },
    {
        "id": "smoke_05",
        "prompt": (
            "A fair coin is flipped 3 times. What is P(at least two heads)?\n"
            "A) 1/4\nB) 3/8\nC) 1/2\nD) 5/8\nAnswer:"
        ),
    },
]


def canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def format_chatml_no_think(user_prompt: str, system_prompt: str = SYSTEM_PROMPT) -> str:
    return (
        f"<|im_start|>system\n{system_prompt}<|im_end|>\n"
        f"<|im_start|>user\n{user_prompt}<|im_end|>\n"
        "<|im_start|>assistant\n<think>\n</think>\n"
    )


def query_completion(server_url: str, formatted_prompt: str, n_probs: int = 32) -> dict[str, Any]:
    payload = {
        "prompt": formatted_prompt,
        "temperature": 0.0,
        "top_k": 1,
        "cache_prompt": False,
        "n_predict": 1,
        "n_probs": n_probs,
    }
    req = urllib.request.Request(
        f"{server_url.rstrip('/')}/completion",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    content = str(data.get("content", ""))
    probs_list = data.get("completion_probabilities") or []
    top_probs: list[dict[str, Any]] = []
    if probs_list and isinstance(probs_list[0], dict):
        top_probs = probs_list[0].get("top_logprobs") or probs_list[0].get("probs") or []

    def _tok_lp(entry: dict[str, Any]) -> tuple[str, float]:
        tok = str(entry.get("token", entry.get("tok_str", "")))
        if "logprob" in entry:
            lp = float(entry["logprob"])
        else:
            p = max(float(entry.get("prob", 1e-30)), 1e-30)
            lp = math.log(p)
        return tok, lp

    top1_tok, top1_lp = _tok_lp(top_probs[0]) if len(top_probs) >= 1 else (content, 0.0)
    top2_tok, top2_lp = _tok_lp(top_probs[1]) if len(top_probs) >= 2 else ("", float("-inf"))
    margin = round(top1_lp - top2_lp, 6) if top2_lp != float("-inf") else None

    return {
        "content": content,
        "top1_token": top1_tok,
        "top1_logprob": round(top1_lp, 6),
        "top2_token": top2_tok,
        "top2_logprob": round(top2_lp, 6) if top2_lp != float("-inf") else None,
        "margin": margin,
    }


def get_llama_version(llama_server_bin: str) -> str:
    try:
        proc = subprocess.run(
            [llama_server_bin, "--version"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        text = (proc.stdout + "\n" + proc.stderr).strip()
        return text.splitlines()[0] if text else "unknown"
    except Exception as exc:
        return f"error: {exc}"


def main() -> int:
    ap = argparse.ArgumentParser(description="5-prompt deterministic parity smoke test for llama-server.")
    ap.add_argument("--server-url", default="http://127.0.0.1:8082")
    ap.add_argument("--llama-bin", default="llama-server")
    ap.add_argument(
        "--model-sha256",
        default="f4ffe03c9139e6a905a5d346f77d9fabdd179367c3280dfd005d1e75ca5ed8c8",
    )
    ap.add_argument("--out", default="parity_receipt.json")
    ap.add_argument("--dry-run", action="store_true", help="Verify prompt formatting & manifest hash without server.")
    args = ap.parse_args()

    formatted = [
        {"id": item["id"], "formatted_prompt": format_chatml_no_think(item["prompt"])}
        for item in SMOKE_PROMPTS
    ]
    smoke_manifest_sha256 = canonical_sha256(formatted)

    if args.dry_run:
        out_doc = {
            "schema": "open_research_checks.parity_smoke.v1",
            "mode": "dry_run",
            "smoke_manifest_sha256": smoke_manifest_sha256,
            "n_prompts": len(formatted),
            "sample_prompt_0": formatted[0]["formatted_prompt"],
        }
        print(json.dumps(out_doc, indent=2))
        return 0

    rows = []
    for item in formatted:
        res = query_completion(args.server_url, item["formatted_prompt"])
        rows.append({"id": item["id"], **res})

    receipt = {
        "schema": "open_research_checks.parity_smoke.v1",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "llama_version": get_llama_version(args.llama_bin),
        "model_sha256": args.model_sha256,
        "smoke_manifest_sha256": smoke_manifest_sha256,
        "results": rows,
    }
    receipt["results_sha256"] = canonical_sha256(rows)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    print(f"Wrote {out_path} | results_sha256={receipt['results_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
