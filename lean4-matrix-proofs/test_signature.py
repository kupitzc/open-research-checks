"""Verify type-level compatibility of `R36WaveguideOAI.lean` against OpenAI's live
`OAI.NumberTheory.Transcendence.schanuel` signature at commit `0a7d702ba75db81ba09de7600adeefcd637588c1`.

NOTE: This tests ONLY signature compatibility (replaces the upstream `theorem` with an `axiom` stub
containing OpenAI's exact verbatim type). It does NOT rebuild OpenAI's 1.4M-line Schanuel proof.
"""
import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from pathlib import Path

REV = "0a7d702ba75db81ba09de7600adeefcd637588c1"
MODULE = "OAI/NumberTheory/Transcendence/Schanuel"
URL = f"https://raw.githubusercontent.com/openai/math/{REV}/lean/{MODULE}.lean"
HERE = Path(__file__).resolve().parent


def resolve_tool(name: str, env: dict) -> str:
    elan = env.get("ELAN_HOME")
    if elan:
        env["PATH"] = str(Path(elan) / "bin") + os.pathsep + env.get("PATH", "")
    exe = shutil.which(name, path=env.get("PATH"))
    if not exe:
        raise SystemExit(f"`{name}` not found on PATH (set ELAN_HOME or add elan/bin to PATH).")
    return exe


def resolve_lean_path(env: dict) -> str:
    pkg_dir = HERE / ".lake" / "packages"
    if pkg_dir.is_dir():
        dirs = sorted(
            str(p / ".lake" / "build" / "lib" / "lean")
            for p in pkg_dir.iterdir()
            if (p / ".lake" / "build" / "lib" / "lean").is_dir()
        )
        if dirs:
            return os.pathsep.join(dirs)
    lake = resolve_tool("lake", env)
    return subprocess.check_output(
        [lake, "env", "python", "-c", "import os; print(os.environ.get('LEAN_PATH', ''))"],
        cwd=str(HERE),
        env=env,
        text=True,
    ).strip()


def main():
    upstream = urllib.request.urlopen(URL, timeout=30).read().decode("utf-8")
    m = re.search(r"(theorem schanuel[\s\S]*?:=)", upstream)
    if not m:
        raise SystemExit("Could not locate `theorem schanuel ... :=` in upstream file!")
    sig_stub = m.group(1).replace("theorem schanuel", "axiom schanuel", 1)[:-2].rstrip()

    env = os.environ.copy()
    lean = resolve_tool("lean", env)
    tmp = Path(tempfile.mkdtemp(prefix="r36_oai_sig_"))
    try:
        mod_file = tmp / f"{MODULE}.lean"
        mod_file.parent.mkdir(parents=True, exist_ok=True)
        mod_file.write_text(
            "\n".join(
                [
                    "import Mathlib.RingTheory.AlgebraicIndependent.TranscendenceBasis",
                    "import Mathlib.FieldTheory.IntermediateField.Adjoin.Basic",
                    "import Mathlib.Analysis.SpecialFunctions.Pow.Real",
                    "namespace OAI.NumberTheory.Transcendence",
                    sig_stub,
                    "end OAI.NumberTheory.Transcendence",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        shutil.copy2(HERE / "R36Waveguide.lean", tmp / "R36Waveguide.lean")
        shutil.copy2(HERE / "R36WaveguideOAI.lean", tmp / "R36WaveguideOAI.lean")

        lp = resolve_lean_path(env)
        env["LEAN_PATH"] = f"{tmp}{os.pathsep}{lp}" if lp else str(tmp)

        subprocess.run(
            [lean, "-o", str(tmp / f"{MODULE}.olean"), str(mod_file)],
            cwd=str(tmp),
            env=env,
            check=True,
        )
        subprocess.run(
            [lean, "-o", str(tmp / "R36Waveguide.olean"), str(tmp / "R36Waveguide.lean")],
            cwd=str(tmp),
            env=env,
            check=True,
        )
        out = subprocess.check_output(
            [lean, str(tmp / "R36WaveguideOAI.lean")],
            cwd=str(tmp),
            env=env,
            text=True,
            stderr=subprocess.STDOUT,
        )
        print("=== SIGNATURE BRIDGE OUTPUT ===")
        print(out)
        assert out.count("OAI.NumberTheory.Transcendence.schanuel") == 3, (
            "Expected all three bridge theorems to depend on OAI.NumberTheory.Transcendence.schanuel!"
        )
        assert "sorryAx" not in out, "Found sorryAx in bridge axioms!"
        print("OK: verbatim signature bridge to openai/math@0a7d702ba75d passed with 0 sorry.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
