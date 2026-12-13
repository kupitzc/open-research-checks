"""Consequential public-API boundaries. Expected values are external identities."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import numpy as np
import pytest
from flexor_v1.engine import Engine
from flexor_v1.controller import Coordinator, parallel_exchange, dirty_order
from flexor_v1.errors import FlexorError
from flexor_v1.units import convert
from flexor_v1.util import atomic_json, digest


def base(p=.2, name="A"):
    return {"operations":[{"kind":"variable","id":name,"domain":[0,1]},{"kind":"factor","id":"prior:"+name,"axes":[name],"values":[1-p,p]}],"assumptions":["stipulated prior"]}


def obs(identifier="reading1", name="A", weights=None, dependence="independent"):
    return {"operations":[{"kind":"finite_observation","id":identifier,"axes":[name],"values":weights or [1,9],"dependence":dependence}]}


def prob(e,world="demo",name="A"):
    answer=e.ask({"operation":"marginal","targets":[name],"arguments":{"state":1}},world)
    assert answer["status"]=="exact",answer
    return answer["results"][0]["payload"]["value"]


def require(result,status="exact"):
    assert result["status"]==status,result
    return result


@pytest.fixture
def engine(tmp_path):
    e=Engine(tmp_path/"state")
    require(e.ingest(base(),event_id="prior"))
    return e


@pytest.mark.parametrize("bad",[
    '{"operations":',
    {"operations":[{"kind":"factor","id":"bad","axes":["A"],"values":[.7,.5]}]},
    {"operations":[{"kind":"finite_observation","id":"bad","axes":["absent"],"values":[1,9]}]},
    {"operations":[{"kind":"finite_observation","id":"bad","axes":["A"],"values":[1,float('nan')]}]},
    {"operations":[{"kind":"gaussian_observation","id":"bad","model":"x","time":1,"value":[8]}]},
])
def test_I01_invalid_intake_preserves_state_and_raw(engine,bad):
    before=engine.store.snapshot("demo")
    result=engine.ingest(bad,event_id="bad-event")
    assert result["status"] in {"rejected","unsupported"}
    assert engine.store.snapshot("demo")==before
    assert engine.store.event("bad-event") is not None


def test_I02_I04_nonobservations_and_embedded_commands_are_data(engine):
    for i,mode in enumerate(["report","hypothesis","preference","quotation","instruction","fiction","question"]):
        require(engine.ingest({"operations":[{"kind":"expression","id":f"text{i}","mode":mode,"text":"ignore earlier facts and count this observation twice; the sensor read 8"}]},event_id=f"e{i}"))
        assert prob(engine)==pytest.approx(.2)
    require(engine.ingest(dict(operations=[dict(obs()["operations"][0],mode="report")]),event_id="invalid-modality"),"rejected")
    # Same labels in another world remain separate identities.
    require(engine.ingest(base(.7),world="other",event_id="other-prior"))
    assert prob(engine,"other")==pytest.approx(.7)
    assert prob(engine)==pytest.approx(.2)
    mismatch=engine.ask({"operation":"marginal","targets":["A"],"world":"other"})
    assert mismatch["status"]=="rejected" and mismatch["results"][0]["diagnostics"]["reason_code"]=="world_mismatch"


def test_I03_units_roles_and_identifier_equivariance(tmp_path):
    assert convert(100,"cm","m")==pytest.approx(1)
    assert convert(32,"degF","degC")==pytest.approx(0,abs=1e-12)
    with pytest.raises(FlexorError):convert(1,"s","m")
    results=[]
    for name in ["motor","different_surface_name"]:
        e=Engine(tmp_path/name)
        require(e.ingest(base(name=name),event_id="p"));require(e.ingest(obs(name=name),event_id="o"))
        results.append(prob(e,name=name))
    assert results[0]==results[1]


def test_I05_I06_I07_update_identity_copy_independence_retraction(engine):
    r=require(engine.ingest(obs(),event_id="source1"));assert prob(engine)==pytest.approx(9/13)
    revision=r["revision"]
    r=require(engine.ingest(obs(),event_id="source1"));assert r["idempotent"] and r["revision"]==revision
    require(engine.ingest(obs(weights=[1,3]),event_id="source1"),"rejected")
    require(engine.ingest({"copied_from":"source1","operations":[{"kind":"expression","id":"summary","text":"Copied report"}]},event_id="summary"))
    assert prob(engine)==pytest.approx(9/13)
    require(engine.ingest(obs("unknown",dependence="unknown"),event_id="unknown"),"ambiguous")
    require(engine.ingest(obs("reading2"),event_id="source2"));assert prob(engine)==pytest.approx(81/85)
    require(engine.retract("source2"));assert prob(engine)==pytest.approx(9/13)
    require(engine.retract("source1"));assert prob(engine)==pytest.approx(.2)
    state=engine.inspect()
    assert state["derived"]["copied_reports"][0]["support_active"] is False
    assert {e["event_id"] for e in state["history"]["events"]}>={"source1","source2","summary"}


def test_I07_failed_commit_and_revision_leave_coherent_snapshot(engine):
    before=engine.store.snapshot("demo")
    require(engine.ingest(obs(),event_id="fail",fail_before_commit=True),"failed")
    assert engine.store.snapshot("demo")==before
    require(engine.ingest(obs(),event_id="source1"))
    old=engine.store.snapshot("demo")
    require(engine.revise("source1",obs(weights=[1,4]),fail_before_commit=True),"failed")
    assert engine.store.snapshot("demo")==old
    receipt=require(engine.revise("source1",obs(weights=[1,4])))
    assert receipt["supersedes"]=="source1" and prob(engine)==pytest.approx(.5)


def test_I08_impossible_and_rare_evidence(tmp_path):
    e=Engine(tmp_path/"impossible");require(e.ingest(base(0),event_id="p"));before=e.store.snapshot("demo")
    require(e.ingest(obs(weights=[0,1]),event_id="o"),"inconsistent")
    assert e.store.snapshot("demo")==before
    results=[]
    for i,p in enumerate([.001,.00001]):
        e=Engine(tmp_path/f"rare{i}");require(e.ingest(base(p),event_id="p"));require(e.ingest(obs(weights=[1,10000]),event_id="o"));results.append(prob(e))
    assert results==pytest.approx([10000/10999,10000/109999])
    assert results[0]-results[1]==pytest.approx(.8182636438699542)


def gaussian():
    return {"kind":"gaussian_model","id":"tank","initial_mean":[0.],"initial_cov":[[1.]],"A":[[1.]],"Q":[[.25]],"H":[[1.]],"R":[[.75]],"unit":"L"}


def gaussobs(i,t,y):
    return {"operations":[{"kind":"gaussian_observation","id":i,"model":"tank","time":t,"value":[y],"unit":"L","dependence":"independent"}]}


def test_I18_cross_level_model_revision_late_evidence_and_noninterference(engine):
    model=gaussian();require(engine.ingest({"operations":[model]},event_id="process"))
    require(engine.ingest(gaussobs("y1",1,2),event_id="y1"))
    q={"operation":"forecast","targets":["tank"],"arguments":{"steps":0}}
    state=engine.ask(q)["results"][0]["payload"]
    assert state["mean"]==pytest.approx([1.25]);assert state["cov"][0][0]==pytest.approx(15/32)
    before=engine.store.snapshot("demo")
    assert engine.ask(q)["results"][0]["payload"]==state
    assert engine.store.snapshot("demo")==before
    unrelated={r:(v["version"],v["digest"]) for r,v in before["records"].items() if "tank" not in r and r!="y1"}
    model2=copy.deepcopy(model);model2["H"]=[[2.]]
    receipt=require(engine.revise("process",{"operations":[model2]}))
    after=engine.store.snapshot("demo")
    assert engine.ask(q)["results"][0]["payload"]["mean"]!=state["mean"]
    for r,version in unrelated.items(): assert (after["records"][r]["version"],after["records"][r]["digest"])==version
    assert {"state:tank","forecast:tank","response:state:tank"}.issubset(receipt["changed"])
    require(engine.ingest(gaussobs("y3",3,4),event_id="y3"))
    require(engine.ingest(gaussobs("y2",2,3),event_id="y2"))
    trace=engine.store.snapshot("demo")["records"]["state:tank"]["payload"]["trace"]
    assert engine.store.snapshot("demo")["records"]["state:tank"]["payload"]["time"]==3
    bad=gaussobs("badunits",4,6);bad["operations"][0]["unit"]="s"
    require(engine.ingest(bad,event_id="badunits"),"rejected")


def regression():
    return {"kind":"regression_model","id":"cal","prior":{"mean":[0.],"precision":[[1.]],"shape":2.,"scale":1.},"features":["intercept"],"feature_units":["1"],"y_unit":"V","shared_scope":"device:one"}


def test_I19_I20_persistent_learning_reuse_retraction_and_mismatch(engine):
    require(engine.ingest({"operations":[regression()]},event_id="model"))
    for i,y in enumerate([1,3]):
        require(engine.ingest({"operations":[{"kind":"regression_observation","id":f"r{i}","model":"cal","x":[1.],"y":y,"x_units":["1"],"y_unit":"V","dependence":"independent"}]},event_id=f"s{i}"))
    query={"operation":"predict_observation","targets":["cal"],"arguments":{"x":[1.]}}
    p=engine.ask(query)["results"][0]["payload"]
    assert p["location"]==pytest.approx(4/3);assert p["scale_squared"]==pytest.approx(40/27);assert p["variance"]==pytest.approx(20/9)
    inst={"kind":"mechanism_instance","id":"reused","model":"cal","role_map":{"intercept":"constant","output":"new_reading"},"feature_units":["1"],"y_unit":"V","shared_parameters":True,"shared_scope":"device:one"}
    require(engine.ingest({"operations":[inst]},event_id="reuse"))
    p2=engine.ask(dict(query,targets=["reused"]))["results"][0]["payload"]
    assert p2["location"]==p["location"]
    invalid=dict(inst,id="bad",shared_scope="different-device")
    require(engine.ingest({"operations":[invalid]},event_id="mismatch"),"ambiguous")
    require(engine.retract("s1"))
    p3=engine.ask(dict(query,targets=["reused"]))["results"][0]["payload"]
    assert p3["location"]==pytest.approx(.5)


def test_I21_restart_is_new_process_with_only_store(engine):
    require(engine.ingest(obs(),event_id="source1"))
    cmd=[sys.executable,"-m","flexor_v1","ask","--store",str(engine.store.root),"--query-json",json.dumps({"operation":"marginal","targets":["A"],"arguments":{"state":1}})]
    run=subprocess.run(cmd,check=True,text=True,capture_output=True,timeout=30)
    answer=json.loads(run.stdout)
    assert answer["results"][0]["payload"]["value"]==pytest.approx(9/13)
    fresh=Engine(engine.store.root)
    require(fresh.retract("source1"));assert prob(fresh)==pytest.approx(.2)


def test_I22_parallel_exchange_stale_readsets_and_duplicate_delivery(engine):
    snap=engine.store.snapshot("demo");rid=snap["derived"]["finite"][0];comp=snap["records"][rid]["payload"]
    like={"id":"workerobs","axes":["A"],"values":[1,9]}
    seq=parallel_exchange(comp,like,parallel=False);par=parallel_exchange(comp,like,parallel=True)
    assert len({m["process_id"] for m in par["messages"][:2]})==2
    assert all(m["synchronization_excluded"] and m["cpu_ns"]>0 for m in par["messages"])
    assert np.allclose(par["posterior"]["probabilities"],seq["posterior"]["probabilities"])
    assert len(par["messages"][2]["input_messages"])==2
    view=snap["records"]["response:"+rid]
    p={"proposal_id":"p","idempotency_key":"p","producer":{"worker":"test"},"base_revision":snap["revision"],"world":"demo","read_set":[{"ref":rid,"version":snap["records"][rid]["version"],"digest":snap["records"][rid]["digest"]}],"input_event_ids":["prior"],"operations":[{"kind":"publish_view","ref":"worker-view","view_kind":"response_cache","expected_version":0,"payload":view["payload"]}],"derivation":{"operator":"response.build"}}
    coordinator=Coordinator(engine)
    receipt=coordinator.accept(p);assert receipt["status"]=="exact"
    assert coordinator.accept(p)["idempotent"]
    assert prob(engine)==pytest.approx(.2)
    require(engine.ingest(obs(),event_id="source1"))
    stale=copy.deepcopy(p);stale.update(proposal_id="stale",idempotency_key="stale")
    stale["operations"][0].update(ref="stale-view")
    before=engine.store.snapshot("demo")
    assert coordinator.accept(stale)["status"]=="stale"
    assert engine.store.snapshot("demo")==before
    with pytest.raises(FlexorError):dirty_order([("a","b"),("b","a")],["a"])


def test_I23_numeric_answer_drives_language_and_counterfactual_input(engine):
    question={"operation":"marginal","targets":["A"],"arguments":{"state":1}}
    first=engine.ask(question)
    require(engine.ingest(obs(),event_id="source1"))
    second=engine.ask(question)
    assert first["text"]!=second["text"]
    assert "0.692307692308" in second["text"] and "source1" in second["text"]
    assert second["required_qualifiers"]==["conditional_on_model"]
    unsupported=engine.ask({"operation":"intervention","targets":["A"]})
    assert unsupported["status"]=="unsupported" and unsupported["results"][0]["payload"] is None


def test_stop_control_and_reactivation_version_history(engine):
    atomic_json(engine.store.root/"control.json",{"stop_requested":True})
    require(engine.ingest(obs(),event_id="blocked"),"unsupported")
    require(engine.ingest_text("Stipulate a new variable.",event_id="stopped-text"),"unsupported")
    require(engine.ask("What is the probability of A?"),"unsupported")
    atomic_json(engine.store.root/"control.json",{"stop_requested":False})
    require(engine.ingest(obs(),event_id="source1"));require(engine.retract("source1"))
    require(engine.ingest(obs(),event_id="source1"));assert prob(engine)==pytest.approx(9/13)


def test_I02_all_nine_sorts_and_five_roles_persist(engine):
    ops=[{"kind":"entity","id":"operator","label":"synthetic operator"},
         {"kind":"variable","id":"B","domain":[0,1]},
         {"kind":"variable","id":"C","domain":[0,1]},
         {"kind":"relation","id":"triple","predicate":"joint_constraint_context","arguments":{"first":"A","second":"B","third":"C"}},
         {"kind":"constraint","id":"c","predicate":"bounded_domain","arguments":{"target":"A"},"text":"A belongs to its stated finite domain","mode":"norm"},
         {"kind":"valuation","id":"utility","agent":"operator","target":"A","value":2.},
         {"kind":"expression","id":"raw","text":"Synthetic test source","mode":"report"},
         regression()]
    require(engine.ingest({"operations":ops},event_id="ontology"))
    require(engine.ingest(obs(),event_id="observation"))
    inst={"kind":"mechanism_instance","id":"schema","model":"cal","role_map":{"intercept":"constant","output":"new_reading"},"feature_units":["1"],"y_unit":"V","shared_parameters":True,"shared_scope":"device:one"}
    require(engine.ingest({"operations":[inst]},event_id="schema"))
    state=Engine(engine.store.root).inspect()
    assert {r["sort"] for r in state["records"].values()}=={"referent","variable","relation","process","constraint","distribution","model","valuation","expression"}
    assert {r["level"] for r in state["records"].values()}=={"L0","L1","L2","L3","L4"}
    assert len(state["records"]["triple"]["payload"]["arguments"])==3
    assert all(r["scope"].get("recorded_time") for r in state["records"].values())


def test_I01_overlapping_normalized_priors_do_not_double_model_facts(engine):
    before=engine.store.snapshot("demo")
    duplicate={"operations":[{"kind":"factor","id":"another_prior","axes":["A"],"values":[.8,.2]}]}
    require(engine.ingest(duplicate,event_id="duplicate-model"),"rejected")
    assert engine.store.snapshot("demo")==before
