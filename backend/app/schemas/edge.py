import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class HardwareProfileEntry(BaseModel):
    vendor: str
    model: str
    count: int
    tdp_watts: int
    flops_fp16: float


class EdgeNodeRegister(BaseModel):
    name: str
    location: str
    region_code: str
    hardware_profile: list[HardwareProfileEntry]


class EdgeNodeRegistered(BaseModel):
    node_id: uuid.UUID
    api_key: str


class EdgeNodeResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    location: str
    region_code: str
    status: str
    hardware_profile: list[Any]
    last_heartbeat_at: datetime | None
    registered_at: datetime


class EdgeHeartbeatCreate(BaseModel):
    available_capacity_pct: float = Field(ge=0.0, le=1.0)
    current_load_pct: float = Field(ge=0.0, le=1.0)
    active_workload_ids: list[uuid.UUID] = Field(default_factory=list)
    metrics: dict[str, Any] = Field(default_factory=dict)


class EdgeHeartbeatResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    node_id: uuid.UUID
    received_at: datetime
    available_capacity_pct: float
    current_load_pct: float
    active_workload_ids: list[Any]
    metrics: dict[str, Any]


class EdgeNodeDetailResponse(BaseModel):
    """Extended node response that includes the 10 most-recent heartbeats."""

    model_config = {"from_attributes": True}

    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    location: str
    region_code: str
    status: str
    hardware_profile: list[Any]
    last_heartbeat_at: datetime | None
    registered_at: datetime
    recent_heartbeats: list[EdgeHeartbeatResponse] = Field(default_factory=list)


class EdgeWorkloadAssignmentResponse(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    tenant_id: uuid.UUID
    workload_id: uuid.UUID
    node_id: uuid.UUID
    assigned_at: datetime
    status: str
    result_reported_at: datetime | None
