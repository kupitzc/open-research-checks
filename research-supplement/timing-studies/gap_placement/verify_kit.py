"""Verify the compact kit against a newly generated full blinded run."""
import argparse
import subprocess
import sys
from pathlib import Path
from common import HERE,freeze,sha

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);p.add_argument("--workers",type=int,default=1)
    args=p.parse_args();out=args.out.resolve();ref=HERE/"run"
    freeze(check=True)
    for script,arguments in [
        ("generate.py",[out,"--seeds",ref/"private"/"seeds.json"]),
        ("fit.py",[out/"shared","--workers",str(args.workers)]),
        ("score.py",[out]),("crosscheck.py",[out])]:
        subprocess.run([sys.executable,"-B",HERE/script,*arguments],check=True)
    for rel in ("private/seeds.json","private/generation.json","shared/data-seal.json","shared/prediction-seal.json",
                "results/scores.json","results/trace-results.csv.gz","results/result-seal.json"):
        if sha(ref/rel)!=sha(out/rel):raise ValueError(f"Receipt mismatch: {rel}")
    print("Fresh data, all five blind fits, the complete truth/prediction receipt and scores verified.")
