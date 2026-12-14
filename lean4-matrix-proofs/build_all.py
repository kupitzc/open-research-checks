"""Fast direct compile of all 7 Matrix Lean 4 modules using resolved `lake env` LEAN_PATH."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODS = [
    "R30ViolationCounts",
    "R31PositiveInfinity",
    "R33EntropyDimension",
    "R34LadderAndBalance",
    "R36Waveguide",
    "R37RelaysAndR25Tally",
    "R38OneTrueTheory",
]


def resolve_tool(name: str, env: dict) -> str:
    elan = env.get("ELAN_HOME")
    if elan:
        env["PATH"] = str(Path(elan) / "bin") + os.pathsep + env.get("PATH", "")
    exe = shutil.which(name, path=env.get("PATH"))
    if not exe:
        raise SystemExit(f"`{name}` not found on PATH (set ELAN_HOME or add elan/bin to PATH).")
    return exe


def resolve_lean_path(env: dict) -> str:
    out_lib = HERE / ".lake" / "build" / "lib" / "lean"
    out_lib.mkdir(parents=True, exist_ok=True)
    pkg_dir = HERE / ".lake" / "packages"
    if pkg_dir.is_dir():
        dirs = [str(out_lib)] + sorted(
            str(p / ".lake" / "build" / "lib" / "lean")
            for p in pkg_dir.iterdir()
            if (p / ".lake" / "build" / "lib" / "lean").is_dir()
        )
        if len(dirs) > 1:
            return os.pathsep.join(dirs)
    lake = resolve_tool("lake", env)
    lp = subprocess.check_output(
        [lake, "env", sys.executable, "-c", "import os; print(os.environ.get('LEAN_PATH', ''))"],
        cwd=str(HERE),
        env=env,
        text=True,
    ).strip()
    return f"{out_lib}{os.pathsep}{lp}" if lp else str(out_lib)


def main():
    env = os.environ.copy()
    lean = resolve_tool("lean", env)
    out_lib = HERE / ".lake" / "build" / "lib" / "lean"
    env["LEAN_PATH"] = resolve_lean_path(env)

    only = sys.argv[1:] if len(sys.argv) > 1 else MODS
    failed = 0
    for m in only:
        t0 = time.time()
        r = subprocess.run(
            [lean, "-o", str(out_lib / f"{m}.olean"), str(HERE / f"{m}.lean")],
            cwd=str(HERE),
            env=env,
            capture_output=True,
            text=True,
        )
        dt = time.time() - t0
        print(f"=== {m} | rc={r.returncode} | {dt:.1f}s ===", flush=True)
        if r.stdout.strip():
            print(r.stdout.strip(), flush=True)
        if r.stderr.strip():
            print(r.stderr.strip(), flush=True)
        if r.returncode != 0:
            failed += 1
    if failed:
        raise SystemExit(f"FAILED: {failed}/{len(only)} modules had compile errors.")
    print(f"ALL {len(only)} MODULES COMPILED CLEANLY (0 errors).", flush=True)


if __name__ == "__main__":
    main()
