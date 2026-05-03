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
