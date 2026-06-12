import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr

from app.core.enums import AccountType, UserRole


class RegisterRequest(BaseModel):
    tenant_name: str | None = None
    email: EmailStr
    password: str
    invite_token: str | None = None
    account_type: AccountType = AccountType.ORGANIZATION


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    role: UserRole


class RefreshRequest(BaseModel):
    refresh_token: str


class ApiKeyCreateResponse(BaseModel):
    id: uuid.UUID
    tenant_id: uuid.UUID
    name: str
    key: str  # raw key shown once at creation
    created_at: datetime
