import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.core.enums import CarbonIntensityType


class RegionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    name: str
    country: str
    grid_zone: str
    latitude: float
    longitude: float
    egress_cost_per_gb: dict[str, object]
    created_at: datetime
    updated_at: datetime


class CarbonIntensitySampleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    region_id: uuid.UUID
    timestamp: datetime
    gco2_per_kwh: float
    type: CarbonIntensityType
    source: str


class CarbonIntensityResponse(BaseModel):
    region: str
    at: datetime
    gco2_per_kwh: float
    source: str
    type: CarbonIntensityType
