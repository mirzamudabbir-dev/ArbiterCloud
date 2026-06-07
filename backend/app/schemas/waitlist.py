import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr

WaitlistStatus = Literal["pending", "invited", "registered", "rejected"]


class WaitlistSubmit(BaseModel):
    email: EmailStr
    source: str = "landing_page"


class WaitlistSubmitResponse(BaseModel):
    message: str


class WaitlistEntryRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    email: str
    status: str
    source: str
    notes: str | None
    invited_at: datetime | None
    registered_at: datetime | None
    created_at: datetime
    updated_at: datetime


class WaitlistUpdate(BaseModel):
    status: WaitlistStatus | None = None
    notes: str | None = None


class WaitlistListResponse(BaseModel):
    items: list[WaitlistEntryRead]
    total: int
    page: int
    limit: int


class WaitlistInviteResponse(BaseModel):
    invite_url: str
    waitlist_entry: WaitlistEntryRead
