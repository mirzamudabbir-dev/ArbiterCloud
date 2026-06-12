import uuid
from collections.abc import AsyncGenerator, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from fastapi import Depends
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.billing.base import BillingAdapter
from app.adapters.billing.razorpay import RazorpayBillingAdapter
from app.adapters.carbon.base import AbstractCarbonAdapter
from app.adapters.carbon.static import StaticCsvAdapter
from app.adapters.compute_accounts.base import ComputeAccountAdapter
from app.adapters.compute_accounts.runpod import RunPodComputeAccountAdapter
from app.adapters.hardware.amd import AmdAdapter
from app.adapters.hardware.base import HardwareAdapter
from app.adapters.hardware.edge import EdgeHardwareAdapter
from app.adapters.hardware.nvidia import NvidiaAdapter
from app.adapters.hardware.registry import HardwareRegistry
from app.adapters.hardware.runpod import RunPodHardwareAdapter
from app.adapters.hardware.tpu import TpuAdapter
from app.config import Settings
from app.core.auth import decode_token
from app.core.enums import OperationalMode, UserRole
from app.core.exceptions import AuthenticationError, AuthorizationError, ModeViolationError
from app.core.security import hash_api_key
from app.db.session import get_session
from app.models.tenant import Tenant
from app.models.user import ApiKey, User
from app.services.carbon_service import CarbonService

_settings = Settings()

_bearer = HTTPBearer(auto_error=False)
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

_MODE_RANK: dict[str, int] = {
    OperationalMode.SHADOW: 0,
    OperationalMode.ADVISORY: 1,
    OperationalMode.GATED: 2,
    OperationalMode.AUTONOMOUS: 3,
}


@dataclass
class CurrentUser:
    id: uuid.UUID | None  # None for API key auth (no associated user row)
    tenant_id: uuid.UUID
    role: UserRole


@dataclass
class _RawClaims:
    user_id: uuid.UUID | None
    tenant_id: uuid.UUID
    role: UserRole


async def get_unscoped_db() -> AsyncGenerator[AsyncSession, None]:
    """Yields a session with no tenant filter — for auth resolution and register/login."""
    async with get_session(tenant_id=None) as session:
        yield session


async def _resolve_claims(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    api_key: str | None = Depends(_api_key_header),
    db: AsyncSession = Depends(get_unscoped_db),
) -> _RawClaims:
    if credentials is not None:
        payload = decode_token(credentials.credentials, _settings)
        if payload.get("type") != "access":
            raise AuthenticationError("Expected an access token")
        return _RawClaims(
            user_id=uuid.UUID(str(payload["sub"])),
            tenant_id=uuid.UUID(str(payload["tenant_id"])),
            role=UserRole(str(payload["role"])),
        )

    if api_key is not None:
        key_hash = hash_api_key(api_key)
        result = await db.execute(select(ApiKey).where(ApiKey.key_hash == key_hash))
        ak = result.scalar_one_or_none()
        if ak is None:
            raise AuthenticationError("Invalid API key")
        ak.last_used_at = datetime.now(UTC)
        return _RawClaims(user_id=None, tenant_id=ak.tenant_id, role=UserRole.ENGINEER)

    raise AuthenticationError("No credentials provided")


async def get_current_tenant(
    claims: _RawClaims = Depends(_resolve_claims),
    db: AsyncSession = Depends(get_unscoped_db),
) -> Tenant:
    result = await db.execute(select(Tenant).where(Tenant.id == claims.tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise AuthenticationError("Tenant not found")
    return tenant


async def get_db(
    tenant: Tenant = Depends(get_current_tenant),
) -> AsyncGenerator[AsyncSession, None]:
    """Yields a tenant-scoped session; all SELECTs auto-filtered to tenant_id."""
    async with get_session(tenant_id=tenant.id) as session:
        yield session


async def get_current_user(
    claims: _RawClaims = Depends(_resolve_claims),
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> CurrentUser:
    if claims.user_id is None:
        return CurrentUser(id=None, tenant_id=tenant.id, role=claims.role)
    result = await db.execute(select(User).where(User.id == claims.user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise AuthenticationError("User not found")
    return CurrentUser(id=user.id, tenant_id=user.tenant_id, role=UserRole(user.role))


def require_admin(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != UserRole.ADMIN:
        raise AuthorizationError("Admin role required")
    return user


def require_mode(minimum_mode: OperationalMode) -> Callable[..., Tenant]:
    """Dependency factory — raises ModeViolationError if tenant mode is below minimum_mode."""
    async def dep(tenant: Tenant = Depends(get_current_tenant)) -> Tenant:
        if _MODE_RANK[tenant.operational_mode] < _MODE_RANK[minimum_mode]:
            raise ModeViolationError(
                f"This action requires {minimum_mode} mode or higher; "
                f"tenant is currently in {tenant.operational_mode} mode"
            )
        return tenant
    return dep  # type: ignore[return-value]


_CSV_PATH = Path(__file__).parent.parent / "seed" / "regions.csv"


@lru_cache(maxsize=1)
def _build_static_adapter() -> StaticCsvAdapter:
    return StaticCsvAdapter(csv_path=_CSV_PATH)


def get_carbon_adapter() -> AbstractCarbonAdapter:
    return _build_static_adapter()


def get_compute_account_adapter() -> ComputeAccountAdapter:
    return RunPodComputeAccountAdapter()


def get_billing_adapter() -> BillingAdapter:
    return RazorpayBillingAdapter(_settings)


async def get_redis() -> AsyncGenerator[Redis, None]:  # type: ignore[type-arg]
    r: Redis = Redis.from_url(_settings.redis_url, decode_responses=True)  # type: ignore[type-arg]
    try:
        yield r
    finally:
        await r.aclose()  # type: ignore[attr-defined]  # redis-py stubs missing aclose


async def get_carbon_service(
    adapter: AbstractCarbonAdapter = Depends(get_carbon_adapter),
    redis: Redis = Depends(get_redis),  # type: ignore[type-arg]
) -> CarbonService:
    return CarbonService(adapter, redis)


_CLOUD_ADAPTERS: list[HardwareAdapter] = [NvidiaAdapter(), AmdAdapter(), TpuAdapter()]


async def get_hardware_registry(
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),  # type: ignore[type-arg]
) -> HardwareRegistry:
    """Per-request registry: stateless cloud adapters + tenant-scoped EdgeHardwareAdapter."""
    registry = HardwareRegistry()
    for adapter in _CLOUD_ADAPTERS:
        registry.register(adapter)
    registry.register(RunPodHardwareAdapter(redis=redis))
    registry.register(EdgeHardwareAdapter(db))
    return registry
