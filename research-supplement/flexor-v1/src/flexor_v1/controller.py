"""Bounded scheduling, typed intermediate exchange, and single-writer proposals."""
from __future__ import annotations
import copy
import json
from .errors import FlexorError
from .ir import Proposal
from .util import digest, dumps, uid


def dirty_order(edges, changed, *, budget=10000, all_nodes=False):
    """Deduplicated topological affected closure. Cycles fail before publication."""
    from collections import defaultdict, deque
    children = defaultdict(set)
    nodes = set(changed)
    for parent, child in edges:
        children[parent].add(child)
        nodes.update((parent,child))
    affected = set(nodes) if all_nodes else set(changed)
    queue = deque(affected)
    visits = 0
    while queue:
        node = queue.popleft()
        visits += 1
        if visits>budget: raise FlexorError("propagation_budget", "Dependency propagation exceeded work budget", "unsupported")
        for child in children[node]:
            if child not in affected:
                affected.add(child); queue.append(child)
    indegree = {n:0 for n in affected}
    for p in affected:
        for c in children[p]:
            if c in affected: indegree[c]+=1
    ready = sorted(n for n,d in indegree.items() if d==0)
    result = []
    while ready:
        n=ready.pop(0); result.append(n)
        for c in sorted(children[n]):
            if c not in affected: continue
            indegree[c]-=1
            if indegree[c]==0: ready.append(c); ready.sort()
    if len(result)!=len(affected): raise FlexorError("dependency_cycle", "Computational dependency cycle detected", "rejected")
    return result


class Coordinator:
    def __init__(self,engine): self.engine=engine

    def accept(self, proposal):
        p = Proposal.model_validate(proposal)
        store = self.engine.store
        with store.connect() as db:
            prior=db.execute("SELECT payload,receipt FROM proposals WHERE idempotency_key=?",(p.idempotency_key,)).fetchone()
        if prior:
            if json.loads(prior["payload"])!=p.model_dump():
                return {"status":"rejected","reason_code":"idempotency_conflict"}
            return dict(json.loads(prior["receipt"]),idempotent=True)
        snapshot=store.snapshot(p.world)
        if store.stopped(): return {"status":"unsupported","reason_code":"stop_requested"}
        if not p.read_set:
            return {"status":"rejected","reason_code":"empty_read_set"}
        for read in p.read_set:
            record=snapshot["records"].get(read.ref)
            if not record or record["version"]!=read.version or record["digest"]!=read.digest:
                return {"status":"stale","reason_code":"read_dependency_changed","ref":read.ref,"revision":snapshot["revision"]}
        for eid in p.input_event_ids:
            event=store.event(eid)
            if not event or event["world"]!=p.world or eid not in snapshot["active_events"]:
                return {"status":"rejected","reason_code":"invalid_source_scope_or_activity"}
        expected_sources=self.engine._sources(snapshot["records"],[r.ref for r in p.read_set])
        if set(expected_sources)!=set(p.input_event_ids):
            return {"status":"rejected","reason_code":"incomplete_source_lineage"}
        candidate=copy.deepcopy(snapshot)
        changed=[]
        for op in p.operations:
            if op.get("kind")!="publish_view" or op.get("view_kind") not in {"response_cache","boolean_moments"}:
                return {"status":"rejected","reason_code":"operation_not_allowlisted"}
            ref=op["ref"]
            old=candidate["records"].get(ref)
            expected=op.get("expected_version",0)
            if (old["version"] if old else 0)!=expected:
                return {"status":"stale","reason_code":"write_version_changed"}
            payload=op["payload"]
            if not isinstance(payload,dict) or "anchor" not in payload:
                return {"status":"rejected","reason_code":"missing_view_anchor"}
            try:
                self._validate_view(op,p,snapshot)
            except (FlexorError,ValueError,TypeError,KeyError) as error:
                return {"status":"rejected","reason_code":getattr(error,"reason_code","invalid_view"),"message":str(error)}
            record=self.engine._record(ref,op["view_kind"],payload,p.world,p.input_event_ids,[r.ref for r in p.read_set])
            record["digest"]=digest(record)
            record["version"]=expected+1
            candidate["records"][ref]=record
            changed.append(ref)
            candidate["dependencies"].extend([r.ref,ref] for r in p.read_set)
        dirty_order(candidate["dependencies"],changed)
        candidate["changed"]=changed
        receipt={"status":"exact","operation":"worker_proposal","proposal_id":p.proposal_id,"changed":changed,"rebased":p.base_revision!=snapshot["revision"],"source_events_added":0}
        try:
            receipt=store.publish(candidate,snapshot["active_events"],snapshot["revision"],receipt,proposal=p.model_dump())
        except FlexorError as e:
            return {"status":e.status,"reason_code":e.reason_code}
        return receipt

    @staticmethod
    def _validate_view(operation,proposal,snapshot):
        """Bounded v1 verification recomputes the declared observable before publication.

        This deliberately costs extra computation; it is not claimed as a fast path.
        """
        import numpy as np
        from .representations import moments,response
        payload=operation["payload"]
        candidates=[snapshot["records"][r.ref] for r in proposal.read_set if snapshot["records"][r.ref]["kind"]=="belief_component"]
        matches=[r for r in candidates if r["payload"]["axes"]==payload.get("axes")]
        if len(matches)!=1: raise FlexorError("view_read_alignment","A view needs exactly one matching component in its read set")
        comp=matches[0]["payload"]
        if payload["anchor"].get("belief_digest")!=digest(comp):
            raise FlexorError("view_anchor_mismatch","View anchor must identify its actual current component")
        if operation["view_kind"]=="response_cache":
            response._validate(payload)
            expected=response.build(comp,anchor=payload["anchor"],coordinates=payload.get("coordinates"),second=payload.get("hessian") is not None)
            keys=["baseline","jacobian"]+(["hessian"] if payload.get("hessian") is not None else [])
            for k in keys:
                if not np.allclose(payload[k],expected[k],rtol=1e-10,atol=1e-12): raise FlexorError("invalid_response_values","Worker derivatives do not match the declared anchor")
            if payload.get("validity")!=expected["validity"] or payload.get("domains")!=expected["domains"]:
                raise FlexorError("invalid_response_contract","Response domains and remainder contract must match kernel semantics")
        else:
            moments._validate(payload)
            expected=moments.encode(comp,anchor=payload["anchor"])
            for key in ("coordinates","basis_version","dtype"):
                if payload.get(key)!=expected.get(key):
                    raise FlexorError("invalid_moment_basis","Moment coordinate metadata differs from the kernel convention")
            if payload.get("domains")!=expected["domains"] or payload.get("moments",{}).get("0")!=1:
                raise FlexorError("invalid_moment_contract","Moment domain order and constant term must match")
            for k,v in payload.get("moments",{}).items():
                if k not in expected["moments"] or not np.isclose(v,expected["moments"][k],atol=1e-12,rtol=1e-10) or payload.get("radii",{}).get(k,0)!=0:
                    raise FlexorError("invalid_moment_values","Published exact retained coefficients must match the anchored component")


def parallel_exchange(component, likelihood, *, parallel=True):
    """Exchange validated numerical messages; timing excludes synchronization."""
    from .controller_workers import exchange
    return exchange(component, likelihood, parallel=parallel)
