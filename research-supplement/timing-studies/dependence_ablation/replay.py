"""Replay the released seed in fresh directories and compare all original receipts."""
import argparse
from pathlib import Path
from common import HERE, FITS, freeze, load, sha
import generate
import fit
import score


def run(root,workers):
    expected=load(HERE/"receipts.json")
    if freeze()!=expected["source"]:
        raise ValueError("Source receipt mismatch")
    root.mkdir(exist_ok=False,parents=True)
    shared,private,predictions=(root/n for n in ("shared","private","predictions"))
    generate.run(shared,private,HERE/"master.json")
    for path,receipt in ((shared/"data-seal.json","data"),(private/"custody-seal.json","custody")):
        if sha(path)!=expected[receipt]:
            raise ValueError(f"Replayed {receipt} differs")
    fit.run(shared,predictions,workers)
    if sha(predictions/"prediction-seal.json")!=expected["predictions"]:
        raise ValueError("Replayed forecast bytes differ")
    for name in FITS:
        if sha(predictions/f"pred-{name}.csv.gz") != expected["fits"][name]:
            raise ValueError(f"{name} differs")
    output=root/"scores.json"
    score.run(shared,private,predictions,output)
    if sha(output)!=expected["scores"]:
        raise ValueError("Replayed score bytes differ")
    print("All receipts matched.")


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("new_directory",type=Path)
    ap.add_argument("--workers",type=int,choices=range(1,4),default=3)
    args=ap.parse_args()
    run(args.new_directory,args.workers)
