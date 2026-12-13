"""Grounded answer realization. The model selects organization, never facts."""
from __future__ import annotations
import json
from ..errors import FlexorError
from .backend import LocalModel

REALIZER_SCHEMA = {"type": "object", "additionalProperties": False, "properties": {
    "organization": {"type": "string", "enum": ["answer_then_sources", "sources_then_answer"]},
    "introduction": {"type": "string", "enum": ["Computed result:", "Under the declared model:", "The available result is:"]},
}, "required": ["organization", "introduction"]}
REALIZER_PROMPT = """Choose a permitted organization and introduction for the given grounded AnswerBundle. Return only the provided schema. You cannot add facts, values, units, causes, certainty, or sources. The deterministic renderer owns every consequential clause. No original archive, simulator truth or conversation memory is available."""


def _number(v):
    if isinstance(v, float):
        return format(v, ".12g")
    return str(v)


def _encoded(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _number(value)
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _result_text(result, labels):
    status = result.get("status", "failed")
    operation = result.get("operation", "query")
    payload = result.get("payload")
    if payload is None:
        diagnostic = result.get("diagnostics", {})
        return f"{operation}: {status}. {diagnostic.get('message') or diagnostic.get('reason_code') or 'No numerical answer is available.'}"
    unit = payload.get("unit")
    suffix = f" {unit}" if unit and unit != "1" else ""
    if "value" in payload and isinstance(payload["value"], (int, float)):
        target = payload.get("variable") or payload.get("target")
        label = labels.get(target, target) if target else operation
        state = payload.get("state")
        subject = f"{label}={state}" if state is not None else label
        text = f"{subject}: {_number(payload['value'])}{suffix} ({status})."
    elif "location" in payload and "scale_squared" in payload:
        text = f"{operation}: Student-t location {_number(payload['location'])}{suffix}, scale squared {_number(payload['scale_squared'])}, degrees of freedom {_number(payload.get('df'))} ({status})."
        if "interval95" in payload:
            text += f" The 95% model predictive interval is {_encoded(payload['interval95'])}{suffix}."
    elif "mean" in payload and "cov" in payload:
        text = f"{operation}: mean {_encoded(payload['mean'])}{suffix}, covariance {_encoded(payload['cov'])}, event time {_encoded(payload.get('time'))} ({status})."
    elif "interval" in payload:
        text = f"{operation}: interval {_encoded(payload['interval'])}{suffix} ({status})."
    elif "probabilities" in payload:
        axes = [labels.get(a, a) for a in payload.get("axes", [])]
        text = f"{operation} for {_encoded(axes)}: probabilities {_encoded(payload['probabilities'])} in ordered domains {_encoded(payload.get('domains', []))} ({status})."
    else:
        text = f"{operation}: {_encoded(payload)} ({status})."
    uncertainty = result.get("uncertainty", {})
    kind = uncertainty.get("kind")
    if kind:
        text += f" Uncertainty: {kind}."
    if uncertainty.get("interpretation"):
        text += " " + uncertainty["interpretation"].rstrip(".") + "."
    loss = result.get("loss", {})
    if loss.get("missing"):
        text += f" Missing distinctions: {_encoded(loss['missing'])}."
    if loss.get("recovery_used"):
        text += " Recovery from an explicitly retained source was used."
    return text


def deterministic_render(bundle, *, organization="answer_then_sources", introduction="Computed result:"):
    labels = bundle.get("allowed_labels", {})
    results = "\n".join(_result_text(r, labels) for r in bundle.get("results", []))
    source_ids = []
    for s in bundle.get("sources", []):
        identifier = s.get("event_id") or s.get("source_ref")
        if identifier and identifier not in source_ids:
            source_ids.append(identifier)
    for r in bundle.get("results", []):
        for identifier in r.get("evidence_ids", []):
            if identifier not in source_ids:
                source_ids.append(identifier)
    sources = "Sources: " + (", ".join(source_ids) if source_ids else "no observation sources; declared model assumptions only") + "."
    qualifiers = bundle.get("required_qualifiers", [])
    if "conditional_on_model" in qualifiers:
        results += "\nAll numerical conclusions are conditional on the declared model and admitted evidence."
    for qualifier in qualifiers:
        if qualifier != "conditional_on_model":
            results += "\nRequired qualifier: " + str(qualifier) + "."
    limitations = bundle.get("limitations", [])
    if limitations:
        results += "\nLimitations: " + "; ".join(str(x) for x in limitations) + "."
    body = sources + "\n" + results if organization == "sources_then_answer" else results + "\n" + sources
    return introduction + "\n" + body


def realize(bundle, *, model=None, use_model=True, question=None):
    """Return {text,receipt}; no factual text from the LLM reaches the answer.

    The optional question is not forwarded: the answer bundle alone supplies the
    authorized content. Every number/source/qualifier is assembled deterministically.
    """
    if hasattr(bundle, "model_dump"):
        bundle = bundle.model_dump(exclude_none=True)
    # Diagnostic receipts include prompts and complete computation traces. They
    # remain in the returned bundle, but are not necessary factual inputs to the
    # language adapter and must not be recursively fed back into the model.
    surface_bundle = {k: bundle[k] for k in ["status", "required_qualifiers", "limitations", "allowed_labels"] if k in bundle}
    surface_bundle["results"] = [{k: result[k] for k in ["operation", "status", "payload", "uncertainty", "evidence_ids", "scope", "loss"] if k in result} for result in bundle.get("results", [])]
    surface_bundle["sources"] = [{k: source[k] for k in ["event_id", "source_ref"] if k in source} for source in bundle.get("sources", [])]
    choice = {"organization": "answer_then_sources", "introduction": "Computed result:"}
    receipt = {"mode": "deterministic", "verification": "typed_numeric_source_clauses", "model_ref": None}
    if use_model:
        try:
            chosen, model_call = (model or LocalModel()).generate(REALIZER_PROMPT, json.dumps(surface_bundle, sort_keys=True), REALIZER_SCHEMA, purpose="realize", max_tokens=100)
            # Validate again even when a caller supplies a testing adapter.
            import jsonschema
            jsonschema.validate(chosen, REALIZER_SCHEMA)
            choice = chosen
            receipt.update({"mode": "local_model_organization_deterministic_facts", "model_ref": model_call.get("config", {}).get("model"), "model_call": model_call})
        except Exception as e:
            receipt["fallback_reason"] = {"reason_code": getattr(e, "reason_code", "realizer_contract_violation"), "message": str(e)[:2000]}
    text = deterministic_render(bundle, **choice)
    receipt["organization"] = choice["organization"]
    receipt["fact_source"] = "immutable_answer_bundle"
    return {"text": text, "render_receipt": receipt}
