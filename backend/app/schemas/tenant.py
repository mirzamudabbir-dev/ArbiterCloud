import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.core.enums import AccountType, OperationalMode, TenantPlan


class TenantCreate(BaseModel):
    name: str
    plan: TenantPlan = TenantPlan.FREE
    operational_mode: OperationalMode = OperationalMode.SHADOW
    confidence_threshold: float = 0.5
    settings: dict[str, object] = {}


class TenantUpdate(BaseModel):
    name: str | None = None
    plan: TenantPlan | None = None
    confidence_threshold: float | None = None
    settings: dict[str, object] | None = None


class TenantRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    account_type: AccountType
    plan: TenantPlan
    operational_mode: OperationalMode
    confidence_threshold: float
    settings: dict[str, object]
    created_at: datetime
    updated_at: datetime
