import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.enums import ShardingStrategy, WorkloadClass, WorkloadGroupStatus


class ShardCreate(BaseModel):
    """Spec for a single shard within a group submission."""

    shard_index: int
    name: str | None = None
    model_id: uuid.UUID
    framework: str
    data_location: str
    data_size_gb: float
    workload_class: WorkloadClass
    submitted_config: dict[str, object] = Field(default_factory=dict)
    allowed_regions: list[str] = Field(default_factory=list)
    meta: dict[str, object] = Field(default_factory=dict)


class WorkloadGroupCreate(BaseModel):
    name: str
    sharding_strategy: ShardingStrategy
    co_location_required: bool = True
    shared_sla: dict[str, object] = Field(default_factory=dict)
    shards: list[ShardCreate] = Field(min_length=2)


class WorkloadGroupRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    sharding_strategy: ShardingStrategy
    shard_count: int
    co_location_required: bool
    shared_sla: dict[str, object]
    status: WorkloadGroupStatus
    group_confidence: float | None
    created_at: datetime
    updated_at: datetime


class GroupRecommendationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    group_id: uuid.UUID
    type: Literal["group_recommendation"] = "group_recommendation"
    config: dict[str, object]
    per_shard_configs: dict[str, object] | None
    predicted_total_cost_usd: float
    predicted_total_co2e_kg: float
    predicted_total_egress_cost_usd: float
    confidence: float
    explanation: str
    naive_default_baseline: dict[str, object]
    counterfactual_alternatives: dict[str, object]
    generated_at: datetime
    created_at: datetime
    updated_at: datetime


class GroupDataRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    group_id: uuid.UUID
    type: Literal["group_data_request"] = "group_data_request"
    reason: str
    suggested_action: str
    blocking_shard_index: int | None
    details: dict[str, object]
    created_at: datetime
    updated_at: datetime


class WorkloadGroupDetailRead(BaseModel):
    """Group + all shard workloads, for the GET /workload-groups/{id} response."""

    model_config = ConfigDict(from_attributes=True)

    group: WorkloadGroupRead
    shards: list[dict[str, object]]


class WorkloadGroupExecuteResponse(BaseModel):
    group_id: uuid.UUID
    group_recommendation_id: uuid.UUID
    applied_at: datetime
    mode: str


# Discriminated union for the recommendation endpoint — mirrors RecommendationResponse pattern.
GroupRecommendationResponse = Annotated[
    GroupRecommendationRead | GroupDataRequestRead,
    Field(discriminator="type"),
]
