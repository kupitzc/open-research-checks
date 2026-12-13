"""Replay a gzip/JSON ladder certificate using the independent C++20 reader.

Build on Linux or macOS: c++ -O2 -std=c++20 certificate.cpp -o certificate
Build in an MSVC developer prompt: cl /nologo /O2 /std:c++20 /EHsc certificate.cpp
Then run: python verify_threshold.py proof58.json.gz --width 9 --lower 58
"""
import argparse
import gzip
import hashlib
import json
import os
import subprocess
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("proof", type=Path)
    parser.add_argument("--width", type=int, required=True, choices=range(2, 10))
    parser.add_argument("--lower", type=int, required=True)
    parser.add_argument("--root", choices=("ladder", "double", "pendant"), default="ladder")
    parser.add_argument("--reader", type=Path, default=Path(__file__).with_name(
        "certificate.exe" if os.name == "nt" else "certificate"))
    args = parser.parse_args()
    raw = args.proof.read_bytes()
    doc = json.loads(gzip.decompress(raw))
    if (type(doc) is not dict or set(doc) != {"width", "lower", "states"}
            or type(doc["width"]) is not int or doc["width"] != args.width
            or type(doc["lower"]) is not int or doc["lower"] != args.lower
            or type(doc["states"]) is not list):
        raise ValueError("Unexpected certificate header")
    states = doc["states"]
    if any(type(row) is not list or len(row) != 2 or any(type(x) is not int for x in row)
           for row in states):
        raise ValueError("Expected pairs of integers")
    lines = [f"{args.width} {args.lower} {len(states)}"]
    lines.extend(f"{code} {target}" for code, target in states)
    print(f"{args.proof.name}  SHA-256 {hashlib.sha256(raw).hexdigest()}", flush=True)
    subprocess.run([str(args.reader.resolve()), str(args.lower), args.root],
                   input="\n".join(lines).encode("ascii"), check=True)


if __name__ == "__main__":
    main()
