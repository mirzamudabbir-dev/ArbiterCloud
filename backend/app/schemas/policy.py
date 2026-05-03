import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.core.enums import OperationalMode, PolicyResult, WorkloadClass


class PolicyCreate(BaseModel):
    name: str
    enabled: bool = True
    rules: dict[str, object]
    enforcement_mode: OperationalMode = OperationalMode.SHADOW
    workload_class_scope: list[WorkloadClass] | None = None


class PolicyUpdate(BaseModel):
    name: str | None = None
    enabled: bool | None = None
    rules: dict[str, object] | None = None
    enforcement_mode: OperationalMode | None = None
    workload_class_scope: list[WorkloadClass] | None = None


class PolicyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    enabled: bool
    rules: dict[str, object]
    enforcement_mode: OperationalMode
    workload_class_scope: list[str] | None
    created_at: datetime
    updated_at: datetime


class PolicyEvaluationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    workload_id: uuid.UUID
    policy_id: uuid.UUID
    result: PolicyResult
    details: dict[str, object]
    evaluated_at: datetime
    created_at: datetime
    updated_at: datetime
