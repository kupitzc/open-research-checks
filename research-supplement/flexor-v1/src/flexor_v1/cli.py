from __future__ import annotations
import argparse
import csv
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
from .engine import Engine
from .util import atomic_json, now


def csv_document(path):
    operations=[]
    with open(path,newline='',encoding='utf-8') as f:
        for row in csv.DictReader(f):
            common={"id":row["id"],"model":row["model"],"dependence":row.get("dependence") or "unknown"}
            if row.get("time"):
                operations.append(dict(common,kind="gaussian_observation",time=int(row["time"]),value=json.loads(row["value"]),unit=row["unit"]))
            else:
                operations.append(dict(common,kind="regression_observation",x=json.loads(row["x"]),y=float(row["y"]),x_units=json.loads(row["x_units"]),y_unit=row["y_unit"]))
    return {"operations":operations,"source":str(Path(path).name),"assumptions":["CSV columns explicitly declare observation identity, model, units and dependence"]}


def doctor(model=False):
    import numpy as np
    report={"time":now(),"python":sys.version,"executable":sys.executable,"platform":platform.platform(),"dependencies":{},"numeric_solve":np.linalg.solve([[2.,1.],[1.,3.]],[1.,2.]).tolist(),"source_root":str(Path(__file__).resolve().parents[2])}
    for name in ["numpy","scipy","pydantic","jsonschema","pytest"]:
        try: report["dependencies"][name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError: report["dependencies"][name]="missing"
    if model:
        from .language.backend import LocalModel
        backend=LocalModel()
        schema={"type":"object","properties":{"value":{"type":"integer"}},"required":["value"],"additionalProperties":False}
        result,receipt=backend.generate("Return JSON as instructed.","Return value 7.",schema,purpose="doctor",max_tokens=40)
        report["model"]={"result":result,"receipt":receipt,"passed":result=={"value":7}}
    return report


def main(argv=None):
    parser=argparse.ArgumentParser(description="Flexor v1: persistent typed numerical knowledge")
    sub=parser.add_subparsers(dest="command",required=True)
    for name in ["ingest","ask","revise","retract","inspect","stop","resume"]:
        p=sub.add_parser(name);p.add_argument("--store",default="runs/live");p.add_argument("--world",default="demo");p.add_argument("--output")
        if name=="ingest": p.add_argument("--file",required=True);p.add_argument("--event")
        if name=="ask":
            g=p.add_mutually_exclusive_group(required=True);g.add_argument("--question");g.add_argument("--query-json");p.add_argument("--realize-model",action="store_true")
        if name in {"revise","retract"}: p.add_argument("--event",required=True)
        if name=="revise":p.add_argument("--replacement",required=True)
        if name=="inspect":p.add_argument("--include-lineage",action="store_true")
    p=sub.add_parser("doctor");p.add_argument("--model",action="store_true");p.add_argument("--output")
    p=sub.add_parser("migrate")
    for arg in ["input","output","report"]:p.add_argument("--"+arg,required=True)
    p.add_argument("--from-version",default="0.1.0");p.add_argument("--to-version",default="1.0.0")
    p=sub.add_parser("check");p.add_argument("--suite",choices=["interfaces","all"],default="interfaces");p.add_argument("--output",default="runs/checks")
    p=sub.add_parser("demo");p.add_argument("--suite",choices=["core","language","all"],default="core");p.add_argument("--output",default="runs/demos")
    p=sub.add_parser("export");p.add_argument("--run",required=True);p.add_argument("--output",required=True)
    args=parser.parse_args(argv)
    if args.command=="doctor": result=doctor(args.model)
    elif args.command=="migrate":
        from .migration import migrate
        result=migrate(args.input,args.output,args.report,from_version=args.from_version,to_version=args.to_version)
    elif args.command=="check":
        from .verification import run_checks
        result=run_checks(args.output,args.suite)
    elif args.command=="demo":
        from .demonstrations import run_demos
        result=run_demos(args.output,args.suite)
    elif args.command=="export":
        from .packaging import export_run
        result=export_run(args.run,args.output)
    else:
        from .language.backend import LocalModel
        engine=Engine(args.store,language=LocalModel(receipt_dir=Path(args.store)/"language_calls"))
        if args.command=="ingest":
            path=Path(args.file);raw=path.read_text(encoding="utf-8")
            if path.suffix.lower()==".json": result=engine.ingest(raw,args.world,args.event)
            elif path.suffix.lower()==".csv":result=engine.ingest(csv_document(path),args.world,args.event,raw_text=raw,media_type="text/csv")
            else:result=engine.ingest_text(raw,args.world,args.event)
        elif args.command=="ask": result=engine.ask(args.question if args.question else json.loads(args.query_json),args.world,use_model=args.realize_model)
        elif args.command=="revise":result=engine.revise(args.event,json.loads(Path(args.replacement).read_text()))
        elif args.command=="retract":result=engine.retract(args.event)
        elif args.command=="inspect":result=engine.inspect(args.world,args.include_lineage)
        elif args.command in {"stop","resume"}:
            requested=args.command=="stop"
            atomic_json(engine.store.root/"control.json",{"stop_requested":requested,"recorded":now()})
            result={"status":"exact","stop_requested":requested,"semantics":"New bounded operations stop at admission; active transaction commits or rolls back atomically. No daemon or self-restart."}
    if getattr(args,"output",None) and args.command not in {"check","demo","export","migrate"}: atomic_json(args.output,result)
    print(json.dumps(result,indent=2,ensure_ascii=False,allow_nan=False))
    return 2 if result.get("status") in {"failed","rejected","inconsistent","stale"} else 0
