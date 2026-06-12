import uuid

from fastapi import APIRouter, Depends, status
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.core.enums import AccountType, UserRole
from app.core.exceptions import (
    AccountDeactivatedError,
    AuthenticationError,
    AuthorizationError,
    NotFoundError,
)
from app.core.security import generate_api_key, hash_api_key
from app.deps import CurrentUser, get_current_user, get_db, get_redis, get_unscoped_db
from app.models.tenant import Tenant
from app.models.user import ApiKey, User
from app.schemas.auth import (
    ApiKeyCreateResponse,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.user import ApiKeyCreate, ApiKeyRead
from app.services import invite_service

router = APIRouter(prefix="/auth", tags=["auth"])
_settings = Settings()


@router.post("/register", status_code=status.HTTP_201_CREATED, response_model=TokenResponse)
async def register(
    body: RegisterRequest,
    db: AsyncSession = Depends(get_unscoped_db),
    redis: Redis = Depends(get_redis),  # type: ignore[type-arg]
) -> TokenResponse:
    invite = None
    if _settings.arbiter_invite_only:
        if not body.invite_token:
            raise AuthorizationError(
                "Registration is currently invite-only. Your invite link may have expired."
            )
        invite = await invite_service.validate_invite(body.invite_token, db, redis)
        if invite is None:
            raise AuthorizationError(
                "Registration is currently invite-only. Your invite link may have expired."
            )

    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none() is not None:
        raise AuthorizationError("Email already registered")

    user_id = uuid.uuid4()

    # If the invite is scoped to a tenant, join that tenant instead of creating one.
    invite_tenant_id = (
        invite.tenant_id if (invite is not None and hasattr(invite, "tenant_id")) else None
    )

    if invite_tenant_id is not None:
        tenant_result = await db.execute(select(Tenant).where(Tenant.id == invite_tenant_id))
        tenant = tenant_result.scalar_one_or_none()
        if tenant is None:
            raise AuthorizationError("Invite references a tenant that no longer exists.")
        tenant_id = invite_tenant_id
        role = UserRole.ENGINEER
    else:
        if not body.tenant_name and body.account_type != AccountType.INDIVIDUAL:
            raise AuthorizationError(
                "Organisation name is required when registering without a tenant invite."
            )
        tenant_id = uuid.uuid4()
        tenant_name = body.tenant_name or body.email
        tenant = Tenant(id=tenant_id, name=tenant_name, account_type=body.account_type)
        db.add(tenant)
        role = UserRole.ADMIN

    user = User(
        id=user_id,
        tenant_id=tenant_id,
        email=body.email,
        role=role,
        password_hash=hash_password(body.password),
    )
    db.add(user)
    await db.flush()

    if _settings.arbiter_invite_only and body.invite_token:
        await invite_service.consume_invite(body.invite_token, user_id, db, redis)

    access_token = create_access_token(user_id, tenant_id, role, _settings)
    refresh_token, _ = create_refresh_token(user_id, _settings)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user_id,
        tenant_id=tenant_id,
        role=role,
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    body: LoginRequest,
    db: AsyncSession = Depends(get_unscoped_db),
) -> TokenResponse:
    result = await db.execute(select(User).where(User.email == body.email))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise AuthenticationError("Invalid email or password")
    if not user.is_active:
        raise AccountDeactivatedError(
            "Your account has been deactivated. "
            "Contact contact.arbitersystems@gmail.com to restore access."
        )

    role = UserRole(user.role)
    access_token = create_access_token(user.id, user.tenant_id, role, _settings)
    refresh_token, _ = create_refresh_token(user.id, _settings)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=role,
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    body: RefreshRequest,
    db: AsyncSession = Depends(get_unscoped_db),
) -> TokenResponse:
    payload = decode_token(body.refresh_token, _settings)
    if payload.get("type") != "refresh":
        raise AuthenticationError("Expected a refresh token")

    user_id = uuid.UUID(str(payload["sub"]))
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise AuthenticationError("User not found")
    if not user.is_active:
        raise AccountDeactivatedError(
            "Your account has been deactivated. "
            "Contact contact.arbitersystems@gmail.com to restore access."
        )

    role = UserRole(user.role)
    new_access = create_access_token(user.id, user.tenant_id, role, _settings)
    new_refresh, _ = create_refresh_token(user.id, _settings)

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user_id=user.id,
        tenant_id=user.tenant_id,
        role=role,
    )


@router.post(
    "/api-keys", status_code=status.HTTP_201_CREATED, response_model=ApiKeyCreateResponse
)
async def create_api_key(
    body: ApiKeyCreate,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ApiKeyCreateResponse:
    raw_key = generate_api_key()
    api_key = ApiKey(
        id=uuid.uuid4(),
        tenant_id=user.tenant_id,
        key_hash=hash_api_key(raw_key),
        name=body.name,
    )
    db.add(api_key)
    await db.flush()

    return ApiKeyCreateResponse(
        id=api_key.id,
        tenant_id=api_key.tenant_id,
        name=api_key.name,
        key=raw_key,
        created_at=api_key.created_at,
    )


@router.get("/api-keys", response_model=list[ApiKeyRead])
async def list_api_keys(
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ApiKeyRead]:
    result = await db.execute(select(ApiKey))
    keys = result.scalars().all()
    return [ApiKeyRead.model_validate(k) for k in keys]


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_api_key(
    key_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    result = await db.execute(select(ApiKey).where(ApiKey.id == key_id))
    key = result.scalar_one_or_none()
    if key is None:
        raise NotFoundError(f"API key {key_id} not found")
    await db.delete(key)
