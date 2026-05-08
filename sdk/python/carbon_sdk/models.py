from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field


class SLAConfig(BaseModel):
    max_latency_ms: int | None = None
    max_cost_usd: float | None = None
    min_accuracy: float | None = None
    allowed_regions: list[str] = Field(default_factory=list)


class WorkloadSubmit(BaseModel):
    name: str
    workload_class: Literal[
        "latency_critical_inference",
        "background_inference",
        "training",
        "fine_tuning",
        "eval_experiment",
    ]
    model_id: str
    hardware_id: str | None = None
    framework: str | None = None
    batch_size: int | None = None
    data_size_gb: float | None = None
    data_location: str | None = None
    source_region: str | None = None
    expected_duration_s: float | None = None
    sla: SLAConfig = Field(default_factory=SLAConfig)
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkloadResponse(BaseModel):
    id: str
    name: str
    workload_class: str
    status: str
    tenant_id: str
    created_at: str
    updated_at: str


class NaiveDefaultBaseline(BaseModel):
    hardware_id: str
    region: str
    estimated_co2e_kg: float
    estimated_cost_usd: float
    estimated_latency_ms: float | None = None


class CounterfactualAlternative(BaseModel):
    rank: int
    config: dict[str, Any]
    predicted_co2e_kg: float
    predicted_cost_usd: float
    predicted_latency_ms: float | None = None
    confidence: float


class RecommendationResponse(BaseModel):
    type: Literal["recommendation"]
    id: str
    rank: int
    config: dict[str, Any]
    predicted_co2e_kg: float
    predicted_cost_usd: float
    predicted_egress_cost_usd: float
    predicted_latency_ms: float | None = None
    confidence: float
    explanation: str
    naive_default_baseline: NaiveDefaultBaseline
    counterfactual_alternatives: list[CounterfactualAlternative] = Field(default_factory=list)


class DataRequestResponse(BaseModel):
    type: Literal["data_request"]
    id: str
    reason: str
    suggested_action: str
    blocking_recommendation: bool = True


OptimizerResult = Annotated[
    RecommendationResponse | DataRequestResponse,
    Field(discriminator="type"),
]


class RunReport(BaseModel):
    actual_co2e_kg: float
    actual_cost_usd: float
    actual_duration_s: float
    actual_latency_ms: float | None = None
    region: str | None = None
    hardware_id: str | None = None
    notes: str | None = None


class ShadowSavingsReport(BaseModel):
    period_from: str
    period_to: str
    total_workloads: int
    workloads_with_recommendation: int
    estimated_co2e_savings_kg: float
    estimated_cost_savings_usd: float
    by_class: list[dict[str, Any]] = Field(default_factory=list)


class CarbonSDKError(Exception):
    def __init__(self, status: int, title: str, detail: str, code: str = "") -> None:
        super().__init__(f"[{status}] {title}: {detail}")
        self.status = status
        self.title = title
        self.detail = detail
        self.code = code
