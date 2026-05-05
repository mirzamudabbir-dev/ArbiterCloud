import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.core.enums import Architecture, CalibrationStatus, EfficiencySource, Precision


class AIModelRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    family: str
    architecture: Architecture
    parameter_count: int
    framework: str
    default_precision: Precision
    created_at: datetime
    updated_at: datetime


class HardwareRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    vendor: str
    model: str
    tdp_watts: int
    flops_fp16: float
    flops_int8: float
    memory_gb: int
    memory_bandwidth_gbps: float
    flops_class: str
    created_at: datetime
    updated_at: datetime


class EfficiencyProfileRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    model_id: uuid.UUID
    hardware_id: uuid.UUID
    precision: Precision
    throughput_per_sec: float
    avg_utilization: float
    flops_per_watt: float
    confidence_floor: float
    source: EfficiencySource
    source_url: str | None
    measured_at: datetime
    last_validated_at: datetime
    created_at: datetime
    updated_at: datetime


class CalibrationJobCreate(BaseModel):
    model_id: uuid.UUID
    hardware_id: uuid.UUID


class CalibrationJobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    model_id: uuid.UUID
    hardware_id: uuid.UUID
    status: CalibrationStatus
    result_profile_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
