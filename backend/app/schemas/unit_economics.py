import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class BusinessMetricCreate(BaseModel):
    name: str
    unit: str
    description: str = ""


class BusinessMetricRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    unit: str
    description: str
    created_at: datetime
    updated_at: datetime


class OutcomeEventCreate(BaseModel):
    metric_id: uuid.UUID
    workload_run_id: uuid.UUID | None = None
    external_id: str | None = None
    value: float
    metadata: dict[str, object] = {}
    occurred_at: datetime


class OutcomeEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    metric_id: uuid.UUID
    workload_run_id: uuid.UUID | None
    external_id: str | None
    value: float
    occurred_at: datetime


class OutcomeEventBulkCreate(BaseModel):
    events: list[OutcomeEventCreate]


class CostAttributionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    metric_id: uuid.UUID
    period_start: datetime
    period_end: datetime
    total_cost_usd: float
    total_co2e_kg: float
    total_outcome_value: float
    cost_per_unit: float
    co2e_per_unit: float
    workload_count: int
    computed_at: datetime


class AttributionTrendPoint(BaseModel):
    period_start: datetime
    cost_per_unit: float
    co2e_per_unit: float
    workload_count: int


class AttributionTrendResponse(BaseModel):
    metric_id: uuid.UUID
    points: list[AttributionTrendPoint]
