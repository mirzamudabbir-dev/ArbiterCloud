import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class RecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    workload_id: uuid.UUID
    rank: int
    config: dict[str, object]
    predicted_co2e_kg: float
    predicted_cost_usd: float
    predicted_egress_cost_usd: float
    predicted_latency_ms: float
    confidence: float
    explanation: str
    naive_default_baseline: dict[str, object]
    counterfactual_alternatives: dict[str, object]
    generated_at: datetime
    created_at: datetime
    updated_at: datetime


class DataRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    workload_id: uuid.UUID
    reason: str
    suggested_action: str
    blocking_recommendation: bool
    created_at: datetime
    updated_at: datetime


class RecommendationOut(RecommendationRead):
    """Recommendation response with discriminator field (§7)."""

    type: Literal["recommendation"] = "recommendation"


class DataRequestOut(DataRequestRead):
    """DataRequest response with discriminator field (§7)."""

    type: Literal["data_request"] = "data_request"


RecommendationResponse = Annotated[
    RecommendationOut | DataRequestOut,
    Field(discriminator="type"),
]
