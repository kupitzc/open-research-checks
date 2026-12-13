"""Bounded numerical process workers with auditable computation intervals.

Serialization, worker startup, imports, and synchronization are excluded from
the measured interval. Overlap is observed, never manufactured or guaranteed:
the operating system may serialize very small ready jobs. The timestamps bound
useful computations; they are not an instruction-level CPU execution trace.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
import json
import math
import multiprocessing
import os
import time
from typing import Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from .errors import FlexorError
from .inference import finite
from .representations import response
from .util import digest, dumps, finite_tree, uid


_READY_BARRIER = None


@dataclass(frozen=True)
class NumericalJob:
    """Only immutable JSON bytes and scalar scheduling metadata cross workers."""

    role: str
    round: int
    snapshot_digest: str
    payload_json: str
    inputs_json: tuple[str, ...] = ()


class Intermediate(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    schema_version: Literal["1.0.0"] = "1.0.0"
    message_id: str
    kind: Literal["compiled_likelihood", "response_cache", "finite_posterior"]
    producer: Literal["likelihood", "response", "inference", "response_refresh"]
    round: int = Field(ge=1, le=3)
    snapshot_digest: str
    input_messages: list[str]
    consumed_payload_digests: list[str]
    dependency_ids: list[str]
    evidence_ids: list[str]
    evidence_semantics: Literal["computation_only_no_admission"] = "computation_only_no_admission"
    payload_json: str
    payload_digest: str
    start_ns: int
    end_ns: int
    cpu_ns: int
    ready_ns: int
    process_id: int
    synchronization_excluded: Literal[True] = True


def _initialize(barrier):
    global _READY_BARRIER
    _READY_BARRIER = barrier


def _decode_message(raw, expected_snapshot):
    message = Intermediate.model_validate_json(raw)
    if message.snapshot_digest != expected_snapshot:
        raise FlexorError("worker_snapshot_mismatch", "Intermediate belongs to another snapshot")
    payload = json.loads(message.payload_json)
    finite_tree(payload)
    if digest(payload) != message.payload_digest:
        raise FlexorError("worker_digest_mismatch", "Intermediate payload does not match its digest")
    return message, payload


def _compile_likelihood(component, likelihood):
    """Compile named-axis shape/domain checks and a real alignment plan."""
    if math.prod(len(d) for d in component.get("domains", [])) > 4096:
        raise FlexorError("state_budget_exceeded", "Worker exact component exceeds 4096 states", "unsupported")
    axes, domains, probabilities = finite._component(component)
    fid, factor_axes = likelihood.get("id"), likelihood.get("axes")
    if not isinstance(fid, str) or not fid:
        raise FlexorError("factor_identity", "A likelihood requires an event identity")
    if not isinstance(factor_axes, list) or not factor_axes or len(set(factor_axes)) != len(factor_axes):
        raise FlexorError("invalid_axes", "Likelihood axes must be nonempty and distinct")
    if any(a not in axes for a in factor_axes):
        raise FlexorError("unknown_variable", "Worker likelihood references an absent axis")
    expected_domains = [domains[a] for a in factor_axes]
    if likelihood.get("domains") is not None and dumps(likelihood["domains"]) != dumps(expected_domains):
        raise FlexorError("domain_order_mismatch", "Worker likelihood domain ordering differs")
    shape = tuple(len(domains[a]) for a in factor_axes)
    if probabilities.size > 4096 or math.prod(shape) > 4096:
        raise FlexorError("state_budget_exceeded", "Worker exact component exceeds 4096 states", "unsupported")
    values = np.asarray(likelihood["values"], dtype=np.float64)
    if values.shape != shape or not np.isfinite(values).all() or (values < 0).any():
        raise FlexorError("invalid_likelihood", "Likelihood weights must be finite, nonnegative and match named domains")
    order = sorted(range(len(factor_axes)), key=lambda i: axes.index(factor_axes[i]))
    broadcast_shape = [1] * len(axes)
    for i in order:
        broadcast_shape[axes.index(factor_axes[i])] = len(domains[factor_axes[i]])
    return {"factor": dict(likelihood, role="likelihood"), "component_axes": axes,
            "axis_permutation": order, "broadcast_shape": broadcast_shape,
            "support_count": int(np.count_nonzero(values)), "dtype": "float64"}


def _compute(job, payload, inputs):
    if job.role == "likelihood":
        return "compiled_likelihood", _compile_likelihood(payload["component"], payload["likelihood"])
    if job.role == "response":
        return "response_cache", response.build(payload["component"], anchor={"belief_digest": job.snapshot_digest})
    if job.role == "inference":
        by_kind = {message.kind: value for message, value in inputs}
        if len(inputs) != 2 or set(by_kind) != {"compiled_likelihood", "response_cache"}:
            raise FlexorError("worker_message_type", "Inference consumes a compiled likelihood and an anchored response")
        component = payload["component"]
        compiled, cache = by_kind["compiled_likelihood"], by_kind["response_cache"]
        if compiled["component_axes"] != component["axes"] or cache["anchor"]["belief_digest"] != job.snapshot_digest:
            raise FlexorError("worker_dependency_mismatch", "Intermediate coordinates or response anchor changed")
        variables = [{"id": a, "domain": d} for a, d in zip(component["axes"], component["domains"])]
        prior = {"id": "worker:prior", "axes": component["axes"], "values": component["probabilities"], "role": "distribution"}
        posterior = finite.infer(variables, [prior, compiled["factor"]])["components"][0]
        # Both typed outputs affect the result: likelihood changes the posterior;
        # the old response defines an explicit, numerical change readout.
        old = cache["baseline"]
        features = np.indices(tuple(len(d) for d in posterior["domains"])).reshape(len(old), -1).T
        updated_mean = np.asarray(posterior["probabilities"]).ravel() @ features
        posterior["previous_response_baseline"] = old
        posterior["response_change"] = (updated_mean - np.asarray(old)).tolist()
        return "finite_posterior", posterior
    if job.role == "response_refresh":
        if len(inputs) != 1 or inputs[0][0].kind != "finite_posterior":
            raise FlexorError("worker_message_type", "Response refresh consumes the inferred posterior")
        posterior = inputs[0][1]
        return "response_cache", response.build(posterior, anchor={"belief_digest": digest(posterior)})
    raise FlexorError("worker_role", "Unknown numerical worker role")


def _run(job):
    """Executed in one process; never receives a Store or source intake handle."""
    try:
        payload = json.loads(job.payload_json)
        finite_tree(payload)
        inputs = [_decode_message(raw, job.snapshot_digest) for raw in job.inputs_json]
        ready = time.perf_counter_ns()
        if _READY_BARRIER is not None and job.round == 1:
            _READY_BARRIER.wait(timeout=30)
        start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
        kind, result = _compute(job, payload, inputs)
        cpu_end, end = time.process_time_ns(), time.perf_counter_ns()
        finite_tree(result)
        message = Intermediate(message_id=uid("message"), kind=kind, producer=job.role, round=job.round,
            snapshot_digest=job.snapshot_digest, input_messages=[m.message_id for m, _ in inputs],
            consumed_payload_digests=[m.payload_digest for m, _ in inputs],
            dependency_ids=list(payload["component"].get("factor_ids", [])),
            evidence_ids=[payload["likelihood"]["id"]], payload_json=dumps(result), payload_digest=digest(result),
            start_ns=start, end_ns=end, cpu_ns=cpu_end - cpu_start, ready_ns=ready, process_id=os.getpid())
        return {"status": "exact", "message_json": message.model_dump_json()}
    except FlexorError as error:
        # FlexorError's constructor needs structured arguments; an unwrapped
        # exception is not reliably pickleable across Python process boundaries.
        return {"status": error.status, "reason_code": error.reason_code, "message": str(error), "details": error.details}


def _accept(result, expected_snapshot):
    if result["status"] != "exact":
        raise FlexorError(result["reason_code"], result["message"], result["status"], result.get("details"))
    raw = result["message_json"]
    message, _ = _decode_message(raw, expected_snapshot)
    return raw, message


def exchange(component, likelihood, *, parallel=True):
    """Same numerical schedule sequentially or in two isolated processes.

    No source event is admitted here. The caller's coordinator must separately
    check proposal read versions and source provenance before any publication.
    """
    snapshot = digest(component)
    payload = dumps({"component": component, "likelihood": likelihood})
    ready_jobs = [NumericalJob(role, 1, snapshot, payload) for role in ("likelihood", "response")]
    messages = []
    if parallel:
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(max_workers=2, mp_context=context, initializer=_initialize,
                                 initargs=(context.Barrier(2),)) as pool:
            pending = [pool.submit(_run, job) for job in ready_jobs]
            ready = [_accept(future.result(timeout=60), snapshot) for future in pending]
            messages.extend(message for _, message in ready)
            job = NumericalJob("inference", 2, snapshot, payload, tuple(raw for raw, _ in ready))
            inferred = _accept(pool.submit(_run, job).result(timeout=60), snapshot)
            messages.append(inferred[1])
            job = NumericalJob("response_refresh", 3, snapshot, payload, (inferred[0],))
            refreshed = _accept(pool.submit(_run, job).result(timeout=60), snapshot)
            messages.append(refreshed[1])
    else:
        ready = [_accept(_run(job), snapshot) for job in ready_jobs]
        messages.extend(message for _, message in ready)
        inferred = _accept(_run(NumericalJob("inference", 2, snapshot, payload, tuple(raw for raw, _ in ready))), snapshot)
        messages.append(inferred[1])
        refreshed = _accept(_run(NumericalJob("response_refresh", 3, snapshot, payload, (inferred[0],))), snapshot)
        messages.append(refreshed[1])
    overlap = max(0, min(m.end_ns for m in messages[:2]) - max(m.start_ns for m in messages[:2]))
    return {"posterior": json.loads(inferred[1].payload_json), "response": json.loads(refreshed[1].payload_json),
            "messages": [m.model_dump() for m in messages], "parallel": parallel, "overlap_ns": overlap,
            "new_source_events": 0, "worker_backend": "ProcessPoolExecutor(spawn,2)" if parallel else "sequential_reference",
            "overlap_semantics": "intersection_of_useful_compute_intervals_excluding_serialization_startup_and_barrier",
            "method": "computation_only; coordinator admits external evidence separately"}
