"""Run consequential checks and retain test-level and group-level evidence."""
from __future__ import annotations
import importlib.metadata
import json
from pathlib import Path
import platform
import re
import resource
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from .util import atomic_json,digest,now

GROUPS = [
"Parser proposal validation", "Modality, scope and time", "Units and role alignment", "Source data and extraction confidence",
"Actual Bayesian updates", "Identity and evidence dependence", "Transactional revision and retraction", "Impossible and rare evidence",
"Real codecs and positivity", "Missing dependence", "Boolean symmetric-difference update", "Bounds and charged refinement",
"Response tensors", "Approximation validity", "Computations are not observations", "Declared spectral operator",
"Recursive hierarchy, transport and cross terms", "Temporal prediction and observation", "Bayesian parameter learning", "Mechanism reuse and mismatch",
"Restart and interrupted writes", "Worker exchange and stale proposals", "Grounded linguistic output", "No hidden oracle and full costs"]


def source_manifest(root):
    result={}
    for folder in ["src","configs","scripts","fixtures","tests"]:
        for p in sorted((root/folder).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                result[str(p.relative_to(root))]={"bytes":p.stat().st_size,"sha256":digest(p.read_bytes())}
    return result


def run_checks(output="runs/checks",suite="interfaces"):
    root=Path(__file__).resolve().parents[2]
    out=Path(output).resolve();out.mkdir(parents=True,exist_ok=True)
    if (out/"results.json").exists():
        out=out/now().replace(":","-");out.mkdir()
    xml=out/"pytest.xml"
    command=[sys.executable,"-m","pytest","tests/interfaces" if suite=="interfaces" else "tests","-q","--junitxml="+str(xml)]
    begin=time.perf_counter();before=resource.getrusage(resource.RUSAGE_CHILDREN)
    run=subprocess.run(command,cwd=root,capture_output=True,text=True,timeout=1800)
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    (out/"console.txt").write_text(run.stdout+"\n"+run.stderr)
    tests=[]
    if xml.exists():
        for t in ET.parse(xml).getroot().iter("testcase"):
            status="failed" if t.find("failure") is not None or t.find("error") is not None else "skipped" if t.find("skipped") is not None else "passed"
            tests.append({"name":t.attrib["name"],"class":t.attrib.get("classname"),"seconds":float(t.attrib.get("time",0)),"status":status,"failure":"\n".join(x.text or "" for x in list(t) if x.tag in {"failure","error"}) or None})
    counts={s:sum(t["status"]==s for t in tests) for s in ["passed","failed","skipped"]}
    groups=[]
    for i,name in enumerate(GROUPS,1):
        matches=[t for t in tests if re.search(r"[Ii]"+f"{i:02}"+r"(?:_|\b)",t["name"])]
        state="failed" if any(t["status"]=="failed" for t in matches) else "blocked" if not matches else "skipped" if any(t["status"]=="skipped" for t in matches) else "passed"
        groups.append({"id":f"I{i:02}","name":name,"status":state,"tests":[t["class"]+"::"+t["name"] for t in matches],"scope":"executed mechanical boundary checks; real local-language generalization is reported separately"})
    manifest={"run_id":out.name,"time":now(),"suite":suite,"status":"passed" if run.returncode==0 and tests and all(g["status"]=="passed" for g in groups) else "failed","command":command,"returncode":run.returncode,"counts":counts,"group_counts":{s:sum(g["status"]==s for g in groups) for s in ["passed","failed","blocked","skipped"]},"groups":groups,"tests":tests,"cost":{"elapsed_s":time.perf_counter()-begin,"child_cpu_user_s":after.ru_utime-before.ru_utime,"child_cpu_system_s":after.ru_stime-before.ru_stime,"child_peak_rss_kib":after.ru_maxrss,"memory_semantics":"OS high-water mark across child processes; not simultaneous total memory"},"runtime":{"python":sys.version,"platform":platform.platform(),"packages":{p:importlib.metadata.version(p) for p in ["numpy","scipy","pydantic","jsonschema","pytest"]}},"source_manifest":source_manifest(root),"seed_policy":"See fixtures and representation comparison preregistered plan"}
    atomic_json(out/"results.json",manifest)
    return {k:v for k,v in manifest.items() if k not in {"tests","source_manifest"}}
