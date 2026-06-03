import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr


class InviteCreate(BaseModel):
    email: EmailStr | None = None


class InviteRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    tenant_id: uuid.UUID | None
    email: str | None
    token: str
    created_by: uuid.UUID
    used_by: uuid.UUID | None
    used_at: datetime | None
    revoked_at: datetime | None
    expires_at: datetime
    created_at: datetime


class InviteReadWithStatus(InviteRead):
    status: str


class InviteListResponse(BaseModel):
    items: list[InviteReadWithStatus]
    total: int
    page: int
    limit: int
