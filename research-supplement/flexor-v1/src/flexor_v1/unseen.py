"""Frozen, separately authored language probe. Gold never reaches the adapter."""
from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys
import time
import numpy as np
from .engine import Engine
from .language.backend import LocalModel
from .util import atomic_json,digest,now


def _check_fields(case,snapshot,document):
    gold=case["fields"];ops=(document or {}).get("operations",[]);checks=[]
    def add(name,actual,expected): checks.append({"field":name,"actual":actual,"expected":expected,"passed":actual==expected})
    numeric=[o for o in ops if o["kind"] in {"finite_observation","gaussian_observation","regression_observation"}]
    if case.get("nonmeasurement"):
        add("numeric_observations",len(numeric),0)
        add("source_retained",len(ops)>0,True)
    else:
        labels=[o.get("label",o["id"]) for o in ops if o["kind"]=="variable"]
        if "variable_label" in gold:
            add("variable_label",gold["variable_label"] in labels,True)
            var=next((o for o in ops if o.get("label")==gold["variable_label"] and o["kind"]=="variable"),{})
            add("domain_states",sorted(var.get("domain",[])),sorted(gold["domain_states"]))
        if "variables" in gold:
            add("variable_roles",sorted(labels),sorted(gold["variables"]))
        if "model" in gold:
            candidates=[o for o in numeric if o.get("model")==gold["model"]]
            add("model_reference",len(candidates),1)
            actual=candidates[0] if candidates else {}
            for key in ["time","value","unit","x","y","x_units","y_unit"]:
                if key in gold:add(key,actual.get(key),gold[key])
        if "likelihood" in gold:
            matches=[o.get("values") for o in numeric if o["kind"]=="finite_observation"]
            add("likelihood_weights",gold["likelihood"] in matches,True)
        if "sensor_weights" in gold:
            matches=[o.get("values") for o in ops if o["kind"]=="factor" and o["role"]=="likelihood_model"]
            add("sensor_conditionals",gold["sensor_weights"] in matches,True)
        # Compare model quantities before conditioning, independently of answers.
        by_label={o.get("label",o["id"]):o for o in ops if o["kind"]=="variable"}
        priors=[o for o in ops if o["kind"]=="factor" and o["role"]=="distribution"]
        for expectation in gold.get("prior_probabilities",[]):
            var=by_label.get(expectation["variable"],{})
            factors=[o for o in priors if var.get("id") in o["axes"]]
            actual=None
            if len(factors)==1 and expectation["state"] in var["domain"]:
                factor=factors[0]; axis=factor["axes"].index(var["id"])
                actual=float(np.take(np.asarray(factor["values"]),var["domain"].index(expectation["state"]),axis=axis).sum())
            expected=expectation["probability"]
            checks.append({"field":"prior:"+expectation["variable"]+":"+str(expectation["state"]),"actual":actual,"expected":expected,"passed":actual is not None and abs(actual-expected)<1e-10})
        if "joint_roles" in gold:
            roles=gold["joint_roles"];variables=[by_label.get(r["variable"],{}) for r in roles]
            candidates=[o for o in priors if len(o["axes"])==2 and set(o["axes"])=={v.get("id") for v in variables}]
            actual=None
            if len(candidates)==1:
                factor=candidates[0];values=np.asarray(factor["values"])
                index=tuple(variables[[v["id"] for v in variables].index(a)]["domain"].index(roles[[v["id"] for v in variables].index(a)]["state"]) for a in factor["axes"])
                actual=float(values[index])
            expected=gold["joint_probability"]
            checks.append({"field":"joint_role_probability","actual":actual,"expected":expected,"passed":actual is not None and abs(actual-expected)<1e-10})
    add("source_spans",all(bool(o.get("span")) and o["span"] in case["text"] for o in ops) and bool(ops),True)
    return checks


def run_unseen(output,gold_file=None):
    root=Path(__file__).resolve().parents[2]
    goldpath=Path(gold_file) if gold_file else next(root/filename for filename in ["fixtures/unseen_gold_v3.json","fixtures/unseen_gold_v2.json","fixtures/unseen_gold_v1.json"] if (root/filename).exists())
    gold=json.loads(goldpath.read_text())
    out=Path(output).resolve();out.mkdir(parents=True,exist_ok=True)
    if (out/"evaluation.json").exists():
        raise ValueError("Evaluation destination already exists; choose a new run directory to preserve first-run evidence")
    freeze=gold["freeze"]
    hashes={p:digest((root/p).read_bytes()) for p in freeze["code_sha256"]}
    code_unchanged=hashes==freeze["code_sha256"]
    if not code_unchanged: raise ValueError("Frozen language code changed before evaluation; preserve prior gold and create an explicit new version")
    report={"name":"D6_unseen_language","started":now(),"gold_sha256":digest(goldpath.read_bytes()),"gold_authored_at":gold["authored_at_utc"],"freeze":freeze,"language_code_unchanged":True,"core_source_manifest":{str(p.relative_to(root)):digest(p.read_bytes()) for p in (root/"src").rglob("*.py")},"cases":[],"scope":str(len(gold["cases"]))+" separately authored synthetic passages; exploratory finite/measurement subset, no benchmark claim"}
    for case in gold["cases"]:
        path=out/case["id"]
        engine=Engine(path/"store",language=LocalModel(receipt_dir=path/"language_calls"))
        if case.get("setup"):
            setup=engine.ingest(case["setup"],event_id=case["id"]+":context")
            if setup["status"]!="exact": raise ValueError(f"Invalid holdout context {case['id']}: {setup}")
        before=engine.store.snapshot("demo")
        start=time.perf_counter()
        result=engine.ingest_text(case["text"],event_id=case["id"]+":source")
        after=engine.store.snapshot("demo")
        try:document=engine.store.document(case["id"]+":source")
        except Exception:document=None
        record={"id":case["id"],"source":case["text"],"gold":case["fields"],"ingestion":result,"interpreted_document":document,"field_checks":_check_fields(case,after,document),"elapsed_ms":(time.perf_counter()-start)*1000}
        if case.get("nonmeasurement"):
            prior_numeric={r:v["digest"] for r,v in before["records"].items() if v["kind"] in {"belief_component","gaussian_state","parameter_posterior"}}
            after_numeric={r:v["digest"] for r,v in after["records"].items() if v["kind"] in {"belief_component","gaussian_state","parameter_posterior"}}
            record["numeric_state_unchanged"]=prior_numeric==after_numeric
            record["passed"]=all(c["passed"] for c in record["field_checks"]) and record["numeric_state_unchanged"] and result["status"]=="exact"
        else:
            answer=engine.ask(case["question"])
            payload=answer["results"][0].get("payload") or {}
            actual=payload.get(case.get("result_field","value"))
            if isinstance(actual,list) and len(actual)==1:actual=actual[0]
            record.update(question=case["question"],answer=answer,expected_answer=case["expected"],actual_answer=actual)
            record["answer_passed"]=isinstance(actual,(int,float)) and abs(actual-case["expected"])<1e-9 and answer["status"]=="exact"
            record["passed"]=record["answer_passed"] and all(c["passed"] for c in record["field_checks"]) and result["status"]=="exact"
        record["unresolved_count"]=sum(o["kind"]=="expression" and bool(o.get("unresolved_reason")) for o in (document or {}).get("operations",[]))
        record["operation_count"]=len((document or {}).get("operations",[]))
        report["cases"].append(record)
        atomic_json(out/"evaluation.partial.json",report)
        print(f"{case['id']}: {'PASS' if record['passed'] else 'FAIL'}; answer={record.get('actual_answer')} unresolved={record['unresolved_count']}",file=sys.stderr,flush=True)
    # A completely new process receives a novel question and only the persistent store.
    path=out/gold["restart_probe"]["case"]/"store"
    commands=[]
    for action in ["stop","resume"]:
        cmd=[sys.executable,"-m","flexor_v1",action,"--store",str(path)]
        run=subprocess.run(cmd,capture_output=True,text=True,timeout=60)
        commands.append({"command":cmd,"returncode":run.returncode,"stdout":run.stdout,"stderr":run.stderr})
    cmd=[sys.executable,"-m","flexor_v1","ask","--store",str(path),"--question",gold["restart_probe"]["question"]]
    run=subprocess.run(cmd,capture_output=True,text=True,timeout=240)
    try:
        answer=json.loads(run.stdout);value=answer["results"][0]["payload"][gold["restart_probe"].get("result_field","value")]
        if isinstance(value,list) and len(value)==1:value=value[0]
        restart_passed=run.returncode==0 and answer["status"]=="exact" and abs(value-gold["restart_probe"]["expected"])<1e-9 and all(c["returncode"]==0 for c in commands)
    except Exception:
        answer=None;restart_passed=False
    report["restart"]={"stop_resume":commands,"command":cmd,"returncode":run.returncode,"stdout":run.stdout,"stderr":run.stderr,"expected":gold["restart_probe"]["expected"],"passed":restart_passed}
    field_checks=[f for c in report["cases"] for f in c["field_checks"]]
    supported=[c for c in report["cases"] if "answer_passed" in c]
    report["metrics"]={"pass_cases":sum(c["passed"] for c in report["cases"]),"fail_cases":sum(not c["passed"] for c in report["cases"]),"field_checks_passed":sum(f["passed"] for f in field_checks),"field_checks_total":len(field_checks),"supported_answers_correct":sum(c["answer_passed"] for c in supported),"supported_answers_total":len(supported),"unresolved_operations":sum(c["unresolved_count"] for c in report["cases"]),"total_operations":sum(c["operation_count"] for c in report["cases"]),"unsupported_claims_admitted_as_measurements":sum(not c.get("numeric_state_unchanged",True) for c in report["cases"])}
    report["status"]="passed" if all(c["passed"] for c in report["cases"]) and restart_passed else "failed"
    report["finished"]=now();atomic_json(out/"evaluation.json",report)
    return {"name":"D6_unseen_language","status":report["status"],"metrics":report["metrics"],"restart_passed":restart_passed,"trace":str(out/"evaluation.json")}
