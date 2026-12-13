"""Connected acquisition → typed state → numerical inference → durable answer."""
from __future__ import annotations
import copy
import json
import math
from pathlib import Path
import time
from pydantic import ValidationError
import numpy as np
from .errors import FlexorError
from .ir import IntakeDocument, QuerySpec, OperationResult, AnswerBundle, Scope
from .store import Store
from .units import convert, unit_info
from .util import dumps, digest, uid, now
from .inference import finite, learning, temporal

SORTS = {"entity": "referent", "variable": "variable", "factor": "model", "finite_observation": "process", "gaussian_model": "model", "gaussian_observation": "process", "regression_model": "model", "regression_observation": "process", "mechanism_instance": "model", "claim": "expression", "relation": "relation", "constraint": "constraint", "valuation": "valuation", "expression": "expression", "belief_component": "distribution", "gaussian_state": "distribution", "parameter_posterior": "distribution", "forecast": "distribution", "boolean_moments": "distribution", "response_cache": "model", "diffusion_view": "model"}
SUBSTRATES={"entity":"symbolic","variable":"symbolic","relation":"graph","constraint":"symbolic","valuation":"symbolic","expression":"raw","claim":"symbolic","factor":"probabilistic","finite_observation":"probabilistic","gaussian_model":"hybrid","gaussian_observation":"hybrid","regression_model":"hybrid","regression_observation":"hybrid","mechanism_instance":"program","belief_component":"probabilistic","gaussian_state":"probabilistic","parameter_posterior":"probabilistic","forecast":"probabilistic","boolean_moments":"spectral","response_cache":"hybrid","diffusion_view":"spectral"}
MODEL_KINDS = {"factor", "gaussian_model", "regression_model", "variable", "mechanism_instance"}
OBS_KINDS = {"finite_observation", "gaussian_observation", "regression_observation"}


class Engine:
    def __init__(self, path="runs/live", *, spectral=True, max_states=4096, language=None):
        self.store = Store(path)
        self.spectral = spectral
        self.max_states = max_states
        self.language = language

    def _error(self, error, operation, world, event_id=None):
        status = getattr(error, "status", "rejected")
        code = getattr(error, "reason_code", "schema_validation")
        return OperationResult(operation=operation, status=status, snapshot_revision=self.store.snapshot(world)["revision"], scope=Scope(world=world), diagnostics={"reason_code": code, "message": str(error), "event_id": event_id, "details": getattr(error, "details", {})}).model_dump()

    def ingest(self, document, world="demo", event_id=None, raw_text=None, *, fail_before_commit=False, media_type="application/json"):
        begin = time.perf_counter()
        if self.store.stopped():
            return self._error(FlexorError("stop_requested", "No new work is admitted while stopped", "unsupported"), "ingest", world)
        raw = raw_text if raw_text is not None else (document if isinstance(document, str) else json.dumps(document, ensure_ascii=False, sort_keys=True))
        try:
            event_id, new = self.store.acquire(raw, world, event_id, media_type)
            previous = self.store.snapshot(world)
            if event_id in previous["active_events"]:
                return {"status": "exact", "operation": "ingest", "event_id": event_id, "revision": previous["revision"], "idempotent": True, "changed": []}
            if isinstance(document, str):
                document = json.loads(document)
            parsed = IntakeDocument.model_validate(document)
            doc = parsed.model_dump(exclude_none=True)
            self._check_spans(doc, raw_text, media_type)
            self.store.interpretation(event_id, "validated", doc)
            active = previous["active_events"] + [event_id]
            candidate = self._compute(world, active, previous)
            receipt = self._receipt(previous, candidate, "ingest", event_id)
            receipt["elapsed_ms"] = (time.perf_counter()-begin)*1000
            return self.store.publish(candidate, active, previous["revision"], receipt, fail_before_commit)
        except (FlexorError, ValidationError, ValueError, KeyError, TypeError) as error:
            if event_id and self.store.event(event_id):
                self.store.interpretation(event_id, "rejected", None, {"reason_code": getattr(error, "reason_code", "schema_validation"), "message": str(error)})
            return self._error(error, "ingest", world, event_id)

    def ingest_text(self, text, world="demo", event_id=None):
        if self.store.stopped():
            return self._error(FlexorError("stop_requested","No new language or numerical job is admitted while stopped","unsupported"),"ingest_text",world,event_id)
        event_id, _ = self.store.acquire(text, world, event_id, "text/plain")
        if event_id in self.store.snapshot(world)["active_events"]:
            return {"status":"exact", "event_id":event_id, "revision":self.store.snapshot(world)["revision"], "idempotent":True}
        try:
            from .language import compiler
            parsed = compiler.compile_text(text, self.store.snapshot(world), world, event_id=event_id, model=self.language).as_dict()
            document = parsed["document"]
            result = self.ingest(document, world, event_id, text, media_type="text/plain")
            result["language_receipt"] = parsed.get("receipt", {})
            result["unresolved"] = parsed.get("unresolved", [])
            return result
        except (FlexorError, ValueError, KeyError, TypeError) as error:
            self.store.interpretation(event_id, "rejected", None, {"reason_code": getattr(error,"reason_code","language_failure"), "message":str(error)})
            return self._error(error, "ingest_text", world, event_id)

    def _check_spans(self, doc, raw_text, media_type):
        for op in doc["operations"]:
            if op["kind"] in OBS_KINDS and op["mode"] != "observation":
                raise FlexorError("modality_not_evidence", "Reports, quotations and hypothetical observations cannot become likelihoods")
            if op["kind"] in MODEL_KINDS and op["mode"] != "definition":
                raise FlexorError("model_not_stipulated", "Executable model definitions must be explicitly stipulated")
            if media_type == "text/plain":
                span = op.get("span")
                if not span or span not in raw_text:
                    raise FlexorError("missing_source_span", f"Operation {op['id']} has no matching source substring")
            if op.get("span") and raw_text is not None and op["span"] not in raw_text:
                raise FlexorError("invalid_source_span", "Proposed span is absent from acquired text")

    def _record(self, rid, kind, payload, world, source_ids, refs=(), label=None, mode="prediction", assumptions=()):
        level = "L3" if kind in {"factor", "gaussian_model", "regression_model", "response_cache"} else "L2"
        if kind in {"entity", "variable", "claim", "valuation"}: level = "L1"
        if kind == "expression": level = "L0"
        if kind == "mechanism_instance": level = "L4"
        sort = SORTS[kind]
        if kind == "factor" and payload.get("role") == "distribution": sort = "distribution"
        valid_time=payload.get("valid_time",{"kind":"unknown"})
        if kind in {"gaussian_observation","gaussian_state"} and "time" in payload:valid_time={"kind":"step","value":payload["time"]}
        if kind=="forecast" and "latent" in payload:valid_time={"kind":"step","value":payload["latent"]["time"]}
        operations={"belief_component":["marginal","joint","conditional"],"gaussian_state":["forecast"],"parameter_posterior":["predict_mean","predict_observation","parameter_posterior"],"boolean_moments":["moments"],"response_cache":["response"] if "axes" in payload else ["inspect_claim"],"diffusion_view":["routing_priority"]}.get(kind,["inspect_claim"])
        record = {"schema_version":"1.0.0","id":rid, "kind":kind, "sort":sort, "level":level, "substrate":SUBSTRATES[kind], "mode":mode, "label":label or rid, "scope":{"world":world,"perspective":"declared_model","valid_time":valid_time}, "payload":payload, "about":sorted(set(refs)),"epistemic_status":"unresolved" if payload.get("unresolved_reason") else "stipulated" if mode=="definition" else "derived" if mode=="prediction" else "recorded","capabilities":[{"operation":o,"support":"kernel_checked","conditions":"Declared model, view contract and resource budget must permit this operation"} for o in operations],"provenance":{"sources":sorted(set(source_ids)),"derived_from":sorted(set(refs)),"assumptions":sorted(set(assumptions))}, "uncertainty":{"kind":"model_probability" if kind in {"belief_component","gaussian_state","parameter_posterior","forecast"} else "not_applicable"}, "loss":{"recoverability_scope":"payload_only","system_recovery":"source_ledger"}}
        return record

    def _compute(self, world, active, previous):
        from .representations import moments, response, diffusion
        records, definitions, dependencies, assumptions = {}, {}, [], []
        copied = []
        for eid in active:
            doc = self.store.document(eid)
            assumptions.extend(doc["assumptions"])
            if doc.get("copied_from"):
                original = self.store.event(doc["copied_from"])
                if not original or original["world"] != world:
                    raise FlexorError("missing_lineage", "Copied source must reference an acquired event in this world")
                copied.append({"event_id":eid,"copied_from":doc["copied_from"],"support_active":doc["copied_from"] in active})
                rid = "copy:" + eid
                records[rid] = self._record(rid,"expression",{"kind":"expression","text":"Copied report; original source is counted once",**copied[-1]},world,[eid],[doc["copied_from"]],mode="report")
                continue
            for op in doc["operations"]:
                if op["kind"]=="gaussian_model":
                    op=dict(op)
                    op["axes"]=op.get("axes") or [op["id"]+":state:"+str(i) for i in range(len(op["initial_mean"]))]
                    op["measurement_axes"]=op.get("measurement_axes") or [op["id"]+":measurement:"+str(i) for i in range(len(op["H"]))]
                    if len(op["axes"])!=len(op["initial_mean"]) or len(set(op["axes"]))!=len(op["axes"]) or len(op["measurement_axes"])!=len(op["H"]) or len(set(op["measurement_axes"]))!=len(op["measurement_axes"]):
                        raise FlexorError("axis_dimension","Gaussian named axes must be unique and match state/measurement dimensions")
                rid = op["id"]
                if rid in definitions:
                    if definitions[rid][0] != op:
                        raise FlexorError("record_identity_conflict", f"{rid} already has different content; use explicit revision")
                    if op["kind"] in OBS_KINDS:
                        raise FlexorError("observation_identity_conflict", "Observation IDs are unique; use copied_from for derived reports")
                    continue
                definitions[rid] = (op,eid)
                refs = self._refs(op)
                records[rid] = self._record(rid,op["kind"],op,world,[eid],refs,op.get("label"),op["mode"],doc["assumptions"])
                dependencies.extend((ref,rid) for ref in refs)
        for rid,(op,eid) in definitions.items():
            for ref in self._refs(op):
                if ref not in records:
                    raise FlexorError("unknown_reference", f"{rid} references absent record {ref}")
            expected_model={"gaussian_observation":"gaussian_model","regression_observation":"regression_model","finite_observation":"factor","mechanism_instance":"regression_model"}.get(op["kind"])
            if expected_model and op.get("model") and records[op["model"]]["kind"]!=expected_model:
                raise FlexorError("wrong_reference_type",f"{op['kind']} needs a {expected_model} reference")
            if op["kind"]=="variable" and op.get("entity") and records[op["entity"]]["kind"]!="entity":
                raise FlexorError("entity_reference_type","A variable's entity must refer to a typed referent")
            if op["kind"]=="relation":
                actual_roles={role:records[ref]["sort"] for role,ref in op["arguments"].items()}
                if op.get("role_types") and op["role_types"]!=actual_roles:
                    raise FlexorError("relation_role_type","Relation argument sorts do not match declared role signature")
                op["role_types"]=actual_roles
            if op["kind"] == "relation" and op["predicate"] == "causes" and not op.get("causal_model"):
                raise FlexorError("causal_model_required", "A causes relation needs an explicit causal model", "unsupported")
            if op["kind"]=="relation" and op["predicate"]=="causes" and not records[op["causal_model"]]["payload"].get("causal",False):
                raise FlexorError("causal_model_required","The referenced model has no declared causal semantics","unsupported")
            for key in ("unit","y_unit"):
                if op.get(key): unit_info(op[key])
        # The operator selects actual independent computation order before kernels run.
        routing_records=[{"id":r["id"],"refs":r["provenance"]["derived_from"],"family":r["kind"]} for r in records.values()]
        routing=diffusion.route(routing_records,[routing_records[-1]["id"]],enabled=self.spectral) if routing_records and len(routing_records)<=128 else {"enabled":False,"ordered_ids":sorted(records),"limitation":"empty or over-budget local graph"}
        ordered_ids=routing.get("ordered_ids",routing.get("order",sorted(records)))
        priority={rid:i for i,rid in enumerate(ordered_ids)}
        definitions=dict(sorted(definitions.items(),key=lambda item:(priority.get(item[0],len(priority)),item[0])))
        executed_schedule=[]
        variables = [op for op,_ in definitions.values() if op["kind"] == "variable"]
        factor_ops = [op for op,_ in definitions.values() if op["kind"] == "factor"]
        priors=[f for f in factor_ops if f["role"]=="distribution"]
        for i,left in enumerate(priors):
            for right in priors[i+1:]:
                if set(left["axes"]) & set(right["axes"]):
                    raise FlexorError("overlapping_prior_distributions","Overlapping normalized priors cannot be multiplied as separate facts. Compile one joint prior, or explicitly define a potential factorization.","rejected")
        factors = []
        for op in factor_ops:
            axes = op["axes"]
            if len(set(axes)) != len(axes):
                raise FlexorError("invalid_axes", "Factor axes must be distinct")
            if any(records[a]["kind"] != "variable" for a in axes):
                raise FlexorError("wrong_reference_type", "Factor axes must reference variable domains")
            expected_shape = tuple(len(records[a]["payload"]["domain"]) for a in axes)
            if math.prod(expected_shape) > self.max_states:
                raise FlexorError("state_budget_exceeded", "Factor exceeds allocation budget", "unsupported")
            a = np.asarray(op["values"], dtype=float)
            if a.shape != expected_shape or not np.isfinite(a).all() or (a<0).any():
                raise FlexorError("invalid_factor", "Factor shape/nonnegativity/finiteness failed")
            if op.get("domains") is not None and op["domains"] != [records[x]["payload"]["domain"] for x in axes]:
                raise FlexorError("domain_order_mismatch", "Factor supplied domain order differs from declarations")
            if op["role"] != "likelihood_model":
                factors.append({"id":op["id"],"axes":axes,"values":op["values"],"role":op["role"],"domains":op.get("domains")})
        observation_factors = []
        for op,eid in definitions.values():
            if op["kind"] != "finite_observation": continue
            source = records[op["model"]]["payload"] if op.get("model") else op
            if op.get("model") and (source["kind"] != "factor" or source["role"] != "likelihood_model"):
                raise FlexorError("wrong_observation_model", "Finite observation requires a declared likelihood_model")
            if op.get("model") and op["axes"] and op["axes"] != source["axes"]:
                raise FlexorError("role_alignment", "Observation axes do not match likelihood model")
            observation_factors.append({"id":op["id"],"axes":source["axes"],"values":source["values"],"role":"likelihood","event_id":eid,"dependence":op["dependence"]})
        used_axes = {a for f in factors+observation_factors for a in f["axes"]}
        finite_state = finite.infer(sorted([v for v in variables if v["id"] in used_axes],key=lambda v:v["id"]), sorted(factors+observation_factors,key=lambda f:f["id"]), self.max_states) if used_axes else {"components":[]}
        derived = {"finite":[], "gaussian":{}, "regression":{}, "instances":{}, "copied_reports":copied}
        for comp in sorted(finite_state["components"],key=lambda c:min(priority.get(r,len(priority)) for r in c["factor_ids"])):
            executed_schedule.append({"kernel":"finite_views","axes":comp["axes"]})
            local_obs = [f for f in observation_factors if f["id"] in comp["factor_ids"]]
            if len(local_obs)>1 and any(o["dependence"] != "independent" for o in local_obs):
                raise FlexorError("unresolved_dependence", "Multiple likelihood observations in one component require declared conditional independence or one joint likelihood", "ambiguous")
            rid = "belief:" + digest(sorted(comp["axes"]))[:16]
            refs = comp["factor_ids"] + comp["axes"]
            sources = self._sources(records, refs)
            records[rid] = self._record(rid,"belief_component",comp,world,sources,refs,assumptions=self._assumptions(records,refs))
            dependencies.extend((r,rid) for r in refs)
            anchor = {"belief_digest":digest(comp),"model_version":"finite-v1","basis_version":"ordered-domains-v1"}
            if all(len(d)==2 for d in comp["domains"]):
                mv = moments.encode(comp,max_order=min(2,len(comp["axes"])),anchor=anchor)
                rv = response.build(comp,anchor=anchor)
                for tag,kind,payload in [("moments:","boolean_moments",mv),("response:","response_cache",rv)]:
                    vid = tag+rid
                    records[vid] = self._record(vid,kind,payload,world,sources,[rid])
                    dependencies.append((rid,vid))
            derived["finite"].append(rid)
        for mid,(model,eid) in definitions.items():
            if model["kind"] == "gaussian_model":
                executed_schedule.append({"kernel":"gaussian","model":mid})
                obs = []
                for op,oid in definitions.values():
                    if op["kind"] == "gaussian_observation" and op["model"] == mid:
                        obs.append({"event_id":op["id"],"time":op["time"],"value":[convert(v,op["unit"],model["unit"]) for v in op["value"]],"dependence":op["dependence"]})
                self._independent(obs)
                kernel_model = {k:v for k,v in model.items() if v is not None}
                state = temporal.replay(kernel_model,obs)
                rid = "state:"+mid
                refs = [mid]+[o["event_id"] for o in obs]
                sources = self._sources(records,refs)
                records[rid] = self._record(rid,"gaussian_state",dict(state,model=mid,unit=model["unit"],axes=model["axes"],measurement_axes=model["measurement_axes"]),world,sources,refs,assumptions=self._assumptions(records,refs))
                dependencies.extend((r,rid) for r in refs)
                forecast = {"latent":dict(temporal.forecast(state,kernel_model,1,False),axes=model["axes"]),"observation":dict(temporal.forecast(state,kernel_model,1,True),axes=model["measurement_axes"]),"model":mid,"unit":model["unit"]}
                records["forecast:"+mid] = self._record("forecast:"+mid,"forecast",forecast,world,sources,[rid,mid])
                dependencies.extend([(rid,"forecast:"+mid),(mid,"forecast:"+mid)])
                # This is the observation response of the process mean, distinct from finite evidence tilts.
                trace = state.get("trace",[])
                gain = next((t.get("gain") for t in reversed(trace) if t.get("gain") is not None),None)
                anchored_state={k:v for k,v in records[rid]["payload"].items() if k!="model"}
                cache = {"anchor_digest":digest(anchored_state),"model_digest":digest(model),"coordinate":"last_observation_value","gain":gain,"validity":"same model, event ordering and observation time only"}
                records["response:"+rid] = self._record("response:"+rid,"response_cache",cache,world,sources,[rid,mid])
                dependencies.extend([(rid,"response:"+rid),(mid,"response:"+rid)])
                derived["gaussian"][mid] = rid
            elif model["kind"] == "regression_model":
                executed_schedule.append({"kernel":"regression","model":mid})
                if len(model["features"]) != len(model["feature_units"]) or len(model["features"]) != len(model["prior"]["mean"]):
                    raise FlexorError("feature_mapping", "Feature names, units and prior dimensions must match")
                for u in model["feature_units"]: unit_info(u)
                obs = []
                for op,oid in definitions.values():
                    if op["kind"] == "regression_observation" and op["model"] == mid:
                        if len(op["x"]) != len(model["features"]) or len(op["x_units"]) != len(op["x"]):
                            raise FlexorError("feature_mapping", "Observation features and units do not match model")
                        obs.append({"event_id":op["id"],"x":[convert(v,u,t) for v,u,t in zip(op["x"],op["x_units"],model["feature_units"])],"y":convert(op["y"],op["y_unit"],model["y_unit"]),"dependence":op["dependence"]})
                self._independent(obs)
                post = learning.posterior(model["prior"],obs)
                rid = "parameters:"+mid
                refs = [mid]+[o["event_id"] for o in obs]
                records[rid] = self._record(rid,"parameter_posterior",dict(post,model=mid,unit=model["y_unit"],parameter_axes=model["features"],parameter_units=[model["y_unit"] if u=="1" else model["y_unit"]+"/"+u for u in model["feature_units"]]),world,self._sources(records,refs),refs,assumptions=self._assumptions(records,refs))
                dependencies.extend((r,rid) for r in refs)
                derived["regression"][mid] = rid
        for iid,(inst,eid) in definitions.items():
            if inst["kind"] != "mechanism_instance": continue
            model = records[inst["model"]]["payload"]
            if model["kind"] != "regression_model":
                raise FlexorError("unsupported_instance", "Persistent parameter-sharing instance currently supports NIG regression", "unsupported")
            if not inst["role_map"] or set(inst["role_map"]) != set(model["features"]+["output"]) or len(set(inst["role_map"].values())) != len(inst["role_map"]):
                raise FlexorError("role_alignment", "All distinct feature/output roles need a non-collapsed mapping")
            if inst["feature_units"] != model["feature_units"] or inst["y_unit"] != model["y_unit"]:
                raise FlexorError("unit_alignment", "Reuse requires identical declared feature/output units")
            if not inst["shared_parameters"] or inst["shared_scope"] != model["shared_scope"]:
                raise FlexorError("parameter_sharing_unlicensed", "Shared learned parameters need the same explicit shared-parameter scope", "ambiguous")
            pid = derived["regression"][inst["model"]]
            derived["instances"][iid] = pid
            dependencies.append((pid,iid))
        self._acyclic(dependencies)
        routing["executed_schedule"]=executed_schedule
        changed = []
        for rid,record in records.items():
            h = digest(self._semantic(record))
            old = previous["records"].get(rid)
            record["digest"] = h
            record["version"] = old["version"] if old and old["digest"]==h else (old["version"]+1 if old else self.store.last_version(world,rid)+1)
            if old and old["digest"]==h:
                records[rid] = old
            if not old or old["digest"] != h: changed.append(rid)
        return {"world":world,"revision":previous["revision"],"records":records,"derived":derived,"dependencies":[list(e) for e in sorted(set(dependencies))],"active_events":active,"routing":routing,"changed":changed}

    @staticmethod
    def _refs(op):
        refs = list(op.get("axes",[])) if op["kind"] in {"factor","finite_observation"} else []
        if op.get("model"): refs.append(op["model"])
        if op.get("entity"): refs.append(op["entity"])
        if op["kind"] in {"relation","claim","constraint"}: refs.extend(op["arguments"].values())
        if op["kind"] == "valuation": refs.extend([op["agent"],op["target"]])
        if op.get("causal_model"): refs.append(op["causal_model"])
        return sorted(set(refs))

    @staticmethod
    def _sources(records,refs):
        return sorted({s for r in refs for s in records[r]["provenance"]["sources"]})

    @staticmethod
    def _assumptions(records,refs):
        return sorted({s for r in refs for s in records[r]["provenance"]["assumptions"]})

    @staticmethod
    def _semantic(obj):
        if isinstance(obj,dict):
            return {k:Engine._semantic(v) for k,v in obj.items() if k not in {"cost","elapsed_ms","timing","recorded_time"}}
        if isinstance(obj,list): return [Engine._semantic(v) for v in obj]
        return obj

    @staticmethod
    def _independent(obs):
        if len(obs)>1 and any(o["dependence"] != "independent" for o in obs):
            raise FlexorError("unresolved_dependence", "Repeated measurements need declared conditional independence", "ambiguous")

    @staticmethod
    def _acyclic(edges,budget=10000):
        from .controller import dirty_order
        dirty_order(edges, [], budget=budget, all_nodes=True)

    def _receipt(self,previous,candidate,operation,event_id):
        removed = sorted(set(previous["records"])-set(candidate["records"]))
        return {"status":"exact","operation":operation,"event_id":event_id,"previous_revision":previous["revision"],"changed":candidate["changed"],"removed":removed,"active_events":candidate["active_events"],"dependencies":candidate["dependencies"],"changes":[{"ref":r,"before":previous["records"].get(r,{}).get("digest"),"after":candidate["records"].get(r,{}).get("digest"),"before_values":self._numeric_summary(previous["records"].get(r)),"after_values":self._numeric_summary(candidate["records"].get(r))} for r in candidate["changed"]+removed],"method":"source_replay","no_new_evidence_from_propagation":True}

    @staticmethod
    def _numeric_summary(record):
        if not record:return None
        payload=record["payload"]
        keys={"values","probabilities","mean","cov","precision","shape","scale","n","Sxx","Sxy","Syy","A","Q","H","R","x","y","value","time","model","axes","unit","latent","observation","baseline","anchor","anchor_digest","gain","moments"}
        return {k:v for k,v in payload.items() if k in keys}

    def retract(self,event_id,*,fail_before_commit=False):
        event = self.store.event(event_id)
        if not event: return self._error(FlexorError("unknown_event","No such source event","unsupported"),"retract","demo",event_id)
        world = event["world"]
        try:
            if self.store.stopped(): raise FlexorError("stop_requested","No new mutation while stopped","unsupported")
            previous = self.store.snapshot(world)
            if event_id not in previous["active_events"]:
                raise FlexorError("inactive_event","Source is not an active contribution","unsupported")
            active = [e for e in previous["active_events"] if e != event_id]
            candidate = self._compute(world,active,previous)
            return self.store.publish(candidate,active,previous["revision"],self._receipt(previous,candidate,"retract",event_id),fail_before_commit)
        except (FlexorError,ValueError,KeyError,TypeError) as error:
            return self._error(error,"retract",world,event_id)

    def revise(self,event_id,replacement,*,replacement_event_id=None,fail_before_commit=False):
        event = self.store.event(event_id)
        if not event: return self._error(FlexorError("unknown_event","No such source event","unsupported"),"revise","demo",event_id)
        world = event["world"]
        try:
            if self.store.stopped(): raise FlexorError("stop_requested","No new mutation while stopped","unsupported")
            previous = self.store.snapshot(world)
            if event_id not in previous["active_events"]: raise FlexorError("inactive_event","Source is not active","unsupported")
            rid,_ = self.store.acquire(dumps(replacement),world,replacement_event_id)
            doc = IntakeDocument.model_validate(replacement).model_dump(exclude_none=True)
            self._check_spans(doc,None,"application/json")
            self.store.interpretation(rid,"validated",doc,{"supersedes":event_id})
            active = [rid if e==event_id else e for e in previous["active_events"]]
            candidate = self._compute(world,active,previous)
            receipt = self._receipt(previous,candidate,"revise",rid)
            receipt["supersedes"] = event_id
            return self.store.publish(candidate,active,previous["revision"],receipt,fail_before_commit)
        except (FlexorError,ValidationError,ValueError,KeyError,TypeError) as error:
            return self._error(error,"revise",world,event_id)

    def inspect(self,world="demo",include_lineage=True):
        state = self.store.snapshot(world)
        if include_lineage: state["history"] = self.store.history(world)
        state["costs"] = self.store.costs()
        return state

    def ask(self, query, world="demo", *, use_model=False):
        start=time.perf_counter()
        snapshot=self.store.snapshot(world)
        question=query if isinstance(query,str) else None
        query_receipt={}
        try:
            if self.store.stopped():
                raise FlexorError("stop_requested","No new query job is admitted while stopped; inspect remains available","unsupported")
            if isinstance(query,str):
                from .language.query import compile_query
                parsed=compile_query(query,snapshot,world,model=self.language)
                query=parsed.query;query_receipt=parsed.receipt
            if isinstance(query,QuerySpec): spec=query
            else:
                if query.get("world",world)!=world:
                    raise FlexorError("world_mismatch","Explicit query world conflicts with the requested namespace")
                spec=QuerySpec.model_validate(dict(query,world=world))
            if spec.world!=world: raise FlexorError("world_mismatch","Query world does not match requested store namespace")
            result=self._answer(spec,snapshot)
        except (FlexorError,ValidationError,ValueError,KeyError,TypeError) as error:
            spec=QuerySpec(operation="unsupported",world=world)
            result=OperationResult.model_validate(self._error(error,"query",world))
        result.diagnostics["elapsed_ms"]=(time.perf_counter()-start)*1000
        if query_receipt: result.diagnostics["query_compiler"]=query_receipt
        sources=[]
        for eid in result.evidence_ids:
            event=self.store.event(eid)
            spans=[r["payload"].get("span") for r in snapshot["records"].values() if eid in r["provenance"]["sources"] and r["payload"].get("span")]
            sources.append({"event_id":eid,"source_ref":event["raw_digest"] if event else None,"spans":sorted(set(spans))})
        unresolved=[rec for rec in snapshot["records"].values() if rec["kind"]=="expression" and rec["payload"].get("unresolved_reason") and rec["mode"] in {"definition","observation"} and set(rec["provenance"]["sources"])&set(result.evidence_ids)]
        limitations=["Unresolved numerical source content is excluded: "+r["payload"]["unresolved_reason"] for r in unresolved]
        aggregate_status="mixed" if unresolved and result.status=="exact" else result.status
        allowed_ids=set(spec.targets)|{r.ref for r in result.read_set}|set((result.payload or {}).get("axes",[]))
        bundle=AnswerBundle(query_id=spec.query_id,snapshot_revision=snapshot["revision"],status=aggregate_status,results=[result],sources=sources,required_qualifiers=["conditional_on_model"] if result.payload is not None and spec.operation not in {"why_changed","evidence_history","inspect_claim"} else [],allowed_labels={r:rec["label"] for r,rec in snapshot["records"].items() if r in allowed_ids},limitations=limitations).model_dump()
        from .language.realizer import realize
        realized=realize(bundle,use_model=(use_model or question is not None) and not self.store.stopped(),question=question,model=self.language)
        bundle["text"]=realized["text"]
        bundle["render_receipt"]=realized["render_receipt"]
        self.store.save_answer(world,spec.model_dump(),bundle)
        return bundle

    def _answer(self,spec,snapshot):
        from .representations import moments,response
        op=spec.operation; args=spec.arguments; targets=spec.targets; records=snapshot["records"]
        if spec.perspective!="declared_model":
            raise FlexorError("unsupported_perspective","This store answers only its declared-model perspective","unsupported")
        if spec.valid_time.kind!="unknown":
            raise FlexorError("unsupported_time_query","Use forecast steps; arbitrary historical/interval query semantics are not implemented","unsupported")
        if spec.conditions and op not in {"marginal","joint","conditional"}:
            raise FlexorError("unsupported_query_conditions","Hypothetical conditioning is supported only for finite marginal/joint queries","unsupported")
        refs=[];payload=None;status="exact";loss={"missing":[],"recovery_used":False};diagnostics={};uncertainty={"kind":"model_probability","interpretation":"Conditional on the declared generative model and admitted evidence"}
        if op in {"marginal","joint","conditional","moments","response"}:
            if not targets: raise FlexorError("missing_target","A finite query requires target IDs")
            rid=next((r for r in snapshot["derived"].get("finite",[]) if set(targets+list(spec.conditions)).issubset(records[r]["payload"]["axes"])),None)
            if rid is None:
                raise FlexorError("unmodeled_or_cross_component_query","No bounded modeled component contains these targets/conditions","unsupported")
            comp=records[rid]["payload"];refs=[rid]
            if op in {"marginal","joint","conditional"}:
                if spec.conditions: comp=finite.condition(comp,spec.conditions)
                payload=finite.marginal(comp,targets)
                if "state" in args:
                    if len(targets)!=1: raise FlexorError("state_query_arity","State query requires one variable")
                    domain=payload["domains"][0]
                    index=next((i for i,s in enumerate(domain) if dumps(s)==dumps(args["state"])),None)
                    if index is None: raise FlexorError("unknown_state","Requested state is outside declared domain")
                    payload={"kind":"probability","value":payload["probabilities"][index],"variable":targets[0],"state":args["state"]}
                if spec.conditions: payload["conditions"]=spec.conditions;payload["ephemeral"]=True
            elif op=="moments":
                if spec.conditions: raise FlexorError("unsupported_moment_condition","Use explicit tilt fields for moment queries","unsupported")
                vrid="moments:"+rid
                if vrid not in records: raise FlexorError("binary_view_required","Moment queries require a binary component","unsupported")
                view=records[vrid]["payload"];refs.append(vrid)
                fields=args.get("fields",{})
                kwargs={"coordinates":args.get("coordinates","spin_eta"),"probability":args.get("probability",True),"current_anchor":view["anchor"]}
                if spec.recovery_budget:
                    resolver=moments.FactorMomentResolver(comp,rid,view["anchor"])
                    recovered=moments.refine(view,targets,fields,resolver=resolver,budget=spec.recovery_budget,tolerance=spec.tolerance,**kwargs)
                    r=recovered["result"];diagnostics["recovery"]=recovered["recovery"]
                elif args.get("payload_process",False):
                    r=moments.payload_query(view,targets,fields,**kwargs)
                    diagnostics["payload_worker"]=r.get("worker",{})
                else: r=moments.query(view,targets,fields,**kwargs)
                status=r["status"];payload=r.get("payload");loss=r.get("loss",loss)
                diagnostics.update(r.get("diagnostics",{}));diagnostics["missing"]=r.get("missing",[])
                uncertainty={"kind":"structural_ambiguity" if status=="bounded" else "model_probability","interpretation":"Interval encloses compatible retained-moment models; it is not a credible interval" if status=="bounded" else "Computed from declared moments and allowed source recovery"}
            else:
                vrid="response:"+rid
                if vrid not in records: raise FlexorError("binary_view_required","Response cache requires a binary component","unsupported")
                view=records[vrid]["payload"];refs.append(vrid)
                r=response.evaluate(view,args.get("delta",{}),tolerance=spec.tolerance,current_anchor=view["anchor"],order=args.get("order",1))
                if r["status"]=="needs_refinement" and args.get("exact_fallback",True):
                    exact=response.exact_tilt(comp,args.get("delta",{}),coordinates="binary")
                    payload=exact.get("payload",exact)
                    status="exact";loss={"missing":[],"recovery_used":True,"method":"model_recompute"};diagnostics={"cache_decision":r,"fallback":"exact_factor_tilt"}
                else:
                    payload=r.get("payload");status=r["status"];loss=r.get("loss",loss);diagnostics=r.get("diagnostics",{})
                uncertainty={"kind":"numerical_approximation" if status=="approximate" else "model_probability","interpretation":"Evidence-coordinate mean response; Taylor bound is not a probability interval"}
        elif op in {"predict_observation","predict_mean","parameter_posterior"}:
            if len(targets)!=1: raise FlexorError("target_arity","Learning query needs one model or instance")
            mid=targets[0]
            if mid in snapshot["derived"].get("instances",{}):
                pid=snapshot["derived"]["instances"][mid];model_id=records[mid]["payload"]["model"]
                refs=[mid,pid]
            else:
                pid=snapshot["derived"].get("regression",{}).get(mid);model_id=mid;refs=[mid,pid] if pid else []
            if not pid: raise FlexorError("unknown_mechanism","No learned mechanism for this target","unsupported")
            post=records[pid]["payload"];model=records[model_id]["payload"]
            if op=="parameter_posterior": payload=post
            else:
                if "x" not in args: raise FlexorError("missing_features","Prediction needs declared feature values")
                x=args["x"]
                if "x_units" in args:
                    if len(args["x_units"])!=len(x) or len(x)!=len(model["feature_units"]): raise FlexorError("feature_units","Prediction feature units disagree")
                    x=[convert(v,u,t) for v,u,t in zip(x,args["x_units"],model["feature_units"])]
                payload=dict(learning.predict(post,x,observation=op=="predict_observation"),unit=model["y_unit"],target=mid,predicts="new_observation" if op=="predict_observation" else "latent_conditional_mean")
            uncertainty={"kind":"posterior_parameter_and_outcome" if op=="predict_observation" else "posterior_parameter","interpretation":"Student-t scale squared and variance are distinct; sharing requires declared compatible parameter scope"}
        elif op=="forecast":
            if len(targets)!=1: raise FlexorError("target_arity","Forecast needs one process model")
            mid=targets[0];rid=snapshot["derived"].get("gaussian",{}).get(mid)
            if not rid: raise FlexorError("unknown_process","No registered process for this target","unsupported")
            model=records[mid]["payload"];state=records[rid]["payload"]
            payload=dict(temporal.forecast(state,model,args.get("steps",1),args.get("observation",False)),unit=model["unit"],axes=model["measurement_axes"] if args.get("observation",False) else model["axes"],target=mid,predicts="measurement" if args.get("observation",False) else "latent_state")
            refs=[mid,rid];uncertainty={"kind":"gaussian_predictive","interpretation":"Measurement forecasts include measurement noise; latent forecasts omit it"}
        elif op=="why_changed":
            receipts=self.store.latest_receipts(spec.world,args.get("limit",1))
            payload={"kind":"derivation_history","receipts":receipts,"method":"committed dependency trace; no private model reasoning"}
            refs=[r for c in receipts for r in c.get("changed",[]) if r in records]
            uncertainty={"kind":"not_applicable"}
        elif op=="evidence_history":
            payload=self.store.history(spec.world);uncertainty={"kind":"not_applicable"}
        elif op=="inspect_claim":
            if any(t not in records for t in targets): raise FlexorError("unknown_record","A requested record is absent","unsupported")
            payload={"records":[records[t] for t in targets],"truth_semantics":"Record presence establishes a retained report/definition, not external truth"};refs=targets;uncertainty={"kind":"reported_content"}
        else:
            raise FlexorError("unsupported_query",f"Operation {op!r} has no registered semantics; intervention is not observational conditioning","unsupported")
        evidence=self._sources(records,refs) if refs else []
        read_set=[{"ref":r,"version":records[r]["version"],"digest":records[r]["digest"]} for r in sorted(set(refs))]
        scope=Scope(world=spec.world,valid_time={"kind":"step","value":payload["time"]}) if payload and "time" in payload and isinstance(payload["time"],int) else Scope(world=spec.world)
        return OperationResult(operation=op,status=status,snapshot_revision=snapshot["revision"],scope=scope,payload=payload,uncertainty=uncertainty,read_set=read_set,evidence_ids=evidence,assumption_ids=self._assumptions(records,refs) if refs else [],view_refs=[{"ref":r,"version":records[r]["version"]} for r in refs if r.startswith(("moments:","response:"))],loss=loss,diagnostics=diagnostics)
