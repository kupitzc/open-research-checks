"""Strict wire contracts. Kernel-specific semantics are checked before commit."""
from __future__ import annotations
from typing import Annotated, Any, Literal, Union
from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator
from .util import finite_tree, uid

SCHEMA_VERSION = "1.0.0"
Sort = Literal["referent", "variable", "relation", "process", "constraint", "distribution", "model", "valuation", "expression"]
Mode = Literal["definition", "observation", "assertion", "report", "hypothesis", "prediction", "question", "instruction", "norm", "preference", "quotation", "fiction"]
Status = Literal["exact", "bounded", "approximate", "ambiguous", "needs_refinement", "unsupported", "inconsistent", "rejected", "stale", "failed"]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, validate_assignment=True)

    @model_validator(mode="after")
    def all_finite(self):
        finite_tree(self.model_dump())
        return self


class TimeValue(StrictModel):
    kind: Literal["unknown", "instant", "interval", "step", "opaque_legacy"] = "unknown"
    value: str | int | None = None
    end: str | int | None = None
    raw: str | None = None


class Scope(StrictModel):
    world: str
    perspective: str = "declared_model"
    valid_time: TimeValue = Field(default_factory=TimeValue)
    recorded_time: str | None = None
    units: str | None = None


class Operation(StrictModel):
    id: str = Field(min_length=1)
    mode: Mode = "definition"
    span: str | None = None
    label: str | None = None
    valid_time: TimeValue = Field(default_factory=TimeValue)


class Entity(Operation):
    kind: Literal["entity"] = "entity"
    entity_type: str = "physical_entity"


class VariableDomain(Operation):
    kind: Literal["variable"] = "variable"
    domain: list[str | int | float | bool] = Field(min_length=2)
    unit: str = "1"
    entity: str | None = None

    @model_validator(mode="after")
    def unique(self):
        if len({str(x) for x in self.domain}) != len(self.domain):
            raise ValueError("Domain states must be unique without numeric/string alias collisions")
        return self


class FiniteFactor(Operation):
    kind: Literal["factor"] = "factor"
    axes: list[str] = Field(min_length=1)
    values: list[JsonValue]
    role: Literal["distribution", "potential", "likelihood_model"] = "distribution"
    domains: list[list[str | int | float | bool]] | None = None
    causal: bool = False


class FiniteObservation(Operation):
    kind: Literal["finite_observation"] = "finite_observation"
    mode: Mode = "observation"
    axes: list[str] = Field(default_factory=list)
    values: list[JsonValue] | None = None
    model: str | None = None
    dependence: Literal["independent", "unknown"] = "unknown"

    @model_validator(mode="after")
    def one_likelihood(self):
        if (self.values is None) == (self.model is None):
            raise ValueError("Provide exactly one of explicit likelihood values or a model reference")
        if self.values is not None and not self.axes:
            raise ValueError("Explicit likelihood requires named axes")
        return self


class GaussianModel(Operation):
    kind: Literal["gaussian_model"] = "gaussian_model"
    initial_mean: list[float]
    initial_cov: list[list[float]]
    A: list[list[float]]
    Q: list[list[float]]
    H: list[list[float]]
    R: list[list[float]]
    start_time: int = 0
    step: float = Field(default=1., gt=0)
    unit: str
    timestep_unit: str = "s"
    axes: list[str] = Field(default_factory=list)
    measurement_axes: list[str] = Field(default_factory=list)
    B: list[list[float]] | None = None


class GaussianObservation(Operation):
    kind: Literal["gaussian_observation"] = "gaussian_observation"
    mode: Mode = "observation"
    model: str
    time: int
    value: list[float]
    unit: str
    dependence: Literal["independent", "unknown"] = "unknown"


class NIGPrior(StrictModel):
    mean: list[float]
    precision: list[list[float]]
    shape: float = Field(gt=0)
    scale: float = Field(gt=0)


class LinearMechanism(Operation):
    kind: Literal["regression_model"] = "regression_model"
    prior: NIGPrior
    features: list[str] = Field(min_length=1)
    feature_units: list[str] = Field(min_length=1)
    y_unit: str
    shared_scope: str


class RegressionObservation(Operation):
    kind: Literal["regression_observation"] = "regression_observation"
    mode: Mode = "observation"
    model: str
    x: list[float]
    y: float
    x_units: list[str]
    y_unit: str
    dependence: Literal["independent", "unknown"] = "unknown"


class MechanismInstance(Operation):
    kind: Literal["mechanism_instance"] = "mechanism_instance"
    model: str
    role_map: dict[str, str]
    feature_units: list[str]
    y_unit: str
    shared_parameters: bool
    shared_scope: str


class Claim(Operation):
    kind: Literal["claim"] = "claim"
    mode: Mode = "report"
    predicate: str
    arguments: dict[str, str]
    text: str
    polarity: bool = True
    reliability: Literal["unspecified"] = "unspecified"


class RelationTuple(Operation):
    kind: Literal["relation"] = "relation"
    predicate: str
    arguments: dict[str, str] = Field(min_length=1)
    role_types: dict[str, Sort] = Field(default_factory=dict)
    causal_model: str | None = None


class Constraint(Operation):
    kind: Literal["constraint"] = "constraint"
    predicate: str
    arguments: dict[str, str]
    text: str


class Valuation(Operation):
    kind: Literal["valuation"] = "valuation"
    mode: Mode = "preference"
    agent: str
    target: str
    value: float
    unit: str = "1"


class RawExpression(Operation):
    kind: Literal["expression"] = "expression"
    mode: Mode = "report"
    text: str
    unresolved_reason: str | None = None


OperationType = Annotated[Union[Entity, VariableDomain, FiniteFactor, FiniteObservation, GaussianModel, GaussianObservation, LinearMechanism, RegressionObservation, MechanismInstance, Claim, RelationTuple, Constraint, Valuation, RawExpression], Field(discriminator="kind")]


class IntakeDocument(StrictModel):
    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    operations: list[OperationType] = Field(min_length=1)
    assumptions: list[str] = Field(default_factory=list)
    source: str | None = None
    copied_from: str | None = None


class ReadDependency(StrictModel):
    ref: str
    version: int
    digest: str


class QuerySpec(StrictModel):
    query_id: str = Field(default_factory=lambda: uid("query"))
    world: str = "demo"
    perspective: str = "declared_model"
    valid_time: TimeValue = Field(default_factory=TimeValue)
    operation: str
    targets: list[str] = Field(default_factory=list)
    arguments: dict[str, JsonValue] = Field(default_factory=dict)
    tolerance: float = Field(default=1e-6, ge=0)
    recovery_budget: int = Field(default=0, ge=0)
    conditions: dict[str, JsonValue] = Field(default_factory=dict)
    require_sources: bool = True


class OperationResult(StrictModel):
    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    result_id: str = Field(default_factory=lambda: uid("result"))
    operation: str
    status: Status
    snapshot_revision: int
    scope: Scope
    payload: dict[str, JsonValue] | None = None
    uncertainty: dict[str, JsonValue] = Field(default_factory=dict)
    read_set: list[ReadDependency] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    assumption_ids: list[str] = Field(default_factory=list)
    view_refs: list[dict[str, JsonValue]] = Field(default_factory=list)
    loss: dict[str, JsonValue] = Field(default_factory=dict)
    diagnostics: dict[str, JsonValue] = Field(default_factory=dict)


class AnswerBundle(StrictModel):
    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    answer_id: str = Field(default_factory=lambda: uid("answer"))
    query_id: str
    snapshot_revision: int
    status: str
    results: list[OperationResult]
    claims: list[dict[str, JsonValue]] = Field(default_factory=list)
    required_qualifiers: list[str] = Field(default_factory=list)
    sources: list[dict[str, JsonValue]] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
    allowed_labels: dict[str, str] = Field(default_factory=dict)
    render_receipt: dict[str, JsonValue] = Field(default_factory=dict)
    text: str = ""


class Proposal(StrictModel):
    schema_version: Literal["1.0.0"] = SCHEMA_VERSION
    proposal_id: str
    idempotency_key: str
    producer: dict[str, str]
    base_revision: int
    world: str
    read_set: list[ReadDependency]
    input_event_ids: list[str]
    assumption_ids: list[str] = Field(default_factory=list)
    operations: list[dict[str, JsonValue]]
    invalidates: list[str] = Field(default_factory=list)
    artifact_refs: list[str] = Field(default_factory=list)
    derivation: dict[str, JsonValue]


# Immutable derived payload contracts: exact array conventions belong to the kernel.
class BeliefComponent(StrictModel):
    kind: Literal["belief_component"] = "belief_component"
    axes: list[str]
    domains: list[list[JsonValue]]
    probabilities: list[JsonValue]
    log_normalizer: float
    state_count: int
    factor_ids: list[str]


class GaussianState(StrictModel):
    kind: Literal["gaussian_state"] = "gaussian_state"
    mean: list[float]
    cov: list[list[float]]
    time: int
    model: str
    unit: str


class LegacyPayload(StrictModel):
    kind: Literal["legacy"] = "legacy"
    original: dict[str, JsonValue]
    operational_support: Literal["unavailable"] = "unavailable"
