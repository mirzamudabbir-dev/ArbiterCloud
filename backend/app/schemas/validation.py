import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ValidationRecordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    workload_run_id: uuid.UUID
    recommendation_id: uuid.UUID
    variance_co2e: float
    variance_cost: float
    variance_latency: float
    recorded_at: datetime


class VarianceMetrics(BaseModel):
    mean_co2e: float
    mean_cost: float
    mean_latency: float
    record_count: int


class ValidationSummary(BaseModel):
    tenant_id: uuid.UUID
    window_days: int
    metrics: VarianceMetrics
    sustained_variance: float
    variance_7d: VarianceMetrics
    variance_30d: VarianceMetrics
    variance_90d: VarianceMetrics


class ValidationByClass(BaseModel):
    workload_class: str
    metrics: VarianceMetrics


class ValidationByModel(BaseModel):
    model_id: uuid.UUID
    metrics: VarianceMetrics


class VarianceHistogramBucket(BaseModel):
    bucket_start: float
    bucket_end: float
    count: int
