from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field


class SLAConfig(BaseModel):
    max_latency_ms: int | None = None
    max_cost_usd: float | None = None
    min_accuracy: float | None = None


class WorkloadSubmit(BaseModel):
    name: str
    workload_class: Literal[
        "latency_critical_inference",
        "background_inference",
        "training",
        "fine_tuning",
        "eval_experiment",
    ]
    model_id: uuid.UUID
    framework: str
    submitted_config: dict[str, Any]
    data_location: str
    data_size_gb: float
    allowed_regions: list[str] = Field(default_factory=list)
    hardware_id: str | None = None
    batch_size: int | None = None
    source_region: str | None = None
    expected_duration_s: float | None = None
    sla: SLAConfig = Field(default_factory=SLAConfig)
    meta: dict[str, Any] = Field(default_factory=dict)


class WorkloadResponse(BaseModel):
    id: str
    name: str
    workload_class: str
    status: str
    tenant_id: str
    created_at: str
    updated_at: str


class NaiveDefaultBaseline(BaseModel):
    """Baseline profile for the naive default config (submitted_config).

    Mirrors the dict written by optimizer/engine.py into naive_default_baseline.
    """

    config: dict[str, Any]
    predicted_co2e_kg: float | None = None
    predicted_cost_usd: float | None = None
    predicted_egress_cost_usd: float | None = None
    predicted_energy_kwh: float | None = None
    confidence: float | None = None
    source: str | None = None


class CounterfactualAlternative(BaseModel):
    rank: int
    config: dict[str, Any]
    predicted_co2e_kg: float
    predicted_cost_usd: float
    predicted_egress_cost_usd: float | None = None
    predicted_latency_ms: float | None = None
    confidence: float


class CounterfactualAlternatives(BaseModel):
    """Wrapper matching the {"alternatives": [...]} dict stored by the backend."""

    alternatives: list[CounterfactualAlternative] = Field(default_factory=list)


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
    counterfactual_alternatives: CounterfactualAlternatives = Field(
        default_factory=CounterfactualAlternatives
    )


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
    started_at: datetime
    hardware_used: str
    region: str
    finished_at: datetime | None = None
    actual_energy_kwh: float | None = None
    actual_co2e_kg: float | None = None
    actual_cost_usd: float | None = None
    actual_egress_cost_usd: float | None = None
    actual_latency_ms: float | None = None


class ShadowSavingsReport(BaseModel):
    shadow_period_from: datetime
    shadow_period_to: datetime | None
    total_cost_savings_usd: float
    total_carbon_savings_kg: float
    by_class: list[dict[str, Any]] = Field(default_factory=list)


class CatalogModel(BaseModel):
    id: uuid.UUID
    name: str
    family: str
    architecture: str
    parameter_count: int
    framework: str
    default_precision: str


class CatalogHardware(BaseModel):
    id: uuid.UUID
    vendor: str
    model: str
    tdp_watts: int
    flops_fp16: float
    memory_gb: int
    flops_class: str


class ExternalAccountLinkRead(BaseModel):
    id: uuid.UUID
    provider: str
    external_account_id: str
    status: str
    last_synced_at: datetime | None = None
    last_sync_error: str | None = None
    pod_count: int


class SubscriptionRead(BaseModel):
    plan: str
    status: str | None = None
    current_period_end: datetime | None = None
    razorpay_customer_id: str | None = None


class CheckoutSessionResponse(BaseModel):
    checkout_url: str


class CancelSubscriptionResponse(BaseModel):
    status: str


class CarbonSDKError(Exception):
    def __init__(self, status: int, title: str, detail: str, code: str = "") -> None:
        super().__init__(f"[{status}] {title}: {detail}")
        self.status = status
        self.title = title
        self.detail = detail
        self.code = code
