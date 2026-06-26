import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import OperationalMode, ProfileSource, WorkloadClass, WorkloadStatus


class WorkloadCreate(BaseModel):
    name: str
    workload_class: WorkloadClass
    model_id: uuid.UUID
    framework: str
    submitted_config: dict[str, object]
    sla: dict[str, object]
    data_location: str
    data_size_gb: float
    allowed_regions: list[str] = []
    meta: dict[str, object] = {}
    group_id: uuid.UUID | None = None
    shard_index: int | None = None


class WorkloadUpdate(BaseModel):
    name: str | None = None
    status: WorkloadStatus | None = None
    allowed_regions: list[str] | None = None
    meta: dict[str, object] | None = None


class WorkloadRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    workload_class: WorkloadClass
    model_id: uuid.UUID
    framework: str
    status: WorkloadStatus
    submitted_config: dict[str, object]
    sla: dict[str, object]
    data_location: str
    data_size_gb: float
    allowed_regions: list[str]
    meta: dict[str, object]
    group_id: uuid.UUID | None = None
    shard_index: int | None = None
    created_at: datetime
    updated_at: datetime


class WorkloadProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    workload_id: uuid.UUID
    energy_kwh: float = Field(validation_alias="estimated_energy_kwh")
    co2e_kg: float = Field(validation_alias="estimated_co2e_kg")
    cost_usd: float = Field(validation_alias="estimated_cost_usd")
    egress_cost_usd: float = Field(validation_alias="estimated_egress_cost_usd")
    confidence: float
    source: ProfileSource
    similarity_neighbor_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime


class PaginatedWorkloadRead(BaseModel):
    items: list[WorkloadRead]
    total: int
    page: int
    page_size: int


class WorkloadRunCreate(BaseModel):
    started_at: datetime
    finished_at: datetime | None = None
    actual_energy_kwh: float | None = None
    actual_co2e_kg: float | None = None
    actual_cost_usd: float | None = None
    actual_egress_cost_usd: float | None = None
    actual_latency_ms: float | None = None
    hardware_used: str
    region: str


class WorkloadRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    workload_id: uuid.UUID
    started_at: datetime
    finished_at: datetime | None
    actual_energy_kwh: float | None
    actual_co2e_kg: float | None
    actual_cost_usd: float | None
    actual_egress_cost_usd: float | None
    actual_latency_ms: float | None
    hardware_used: str
    region: str


class RecommendationApplyResponse(BaseModel):
    workload_id: uuid.UUID
    recommendation_id: uuid.UUID
    applied_at: datetime
    mode: OperationalMode
