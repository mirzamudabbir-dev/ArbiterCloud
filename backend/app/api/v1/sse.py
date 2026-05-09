import asyncio
import json
import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime

import structlog
from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.core.auth import decode_token
from app.core.enums import UserRole
from app.core.exceptions import AuthenticationError
from app.deps import CurrentUser, get_carbon_service, get_unscoped_db
from app.models.carbon import Region
from app.models.tenant import Tenant
from app.services.carbon_service import CarbonService

log = structlog.get_logger()
router = APIRouter(prefix="/sse", tags=["sse"])

_settings = Settings()
_bearer = HTTPBearer(auto_error=False)
_POLL_INTERVAL = 30  # seconds


async def _resolve_sse_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    token: str | None = Query(None),
    db: AsyncSession = Depends(get_unscoped_db),
) -> CurrentUser:
    """Validates JWT from Authorization header or ?token= query param.

    EventSource cannot send custom headers, so ?token= is the only viable auth
    path for browser-native SSE connections.
    """
    raw_token: str | None = None
    if credentials is not None:
        raw_token = credentials.credentials
    elif token is not None:
        raw_token = token
    else:
        raise AuthenticationError("No credentials provided")

    payload = decode_token(raw_token, _settings)
    if payload.get("type") != "access":
        raise AuthenticationError("Expected an access token")

    tenant_id = uuid.UUID(str(payload["tenant_id"]))
    result = await db.execute(select(Tenant).where(Tenant.id == tenant_id))
    tenant = result.scalar_one_or_none()
    if tenant is None:
        raise AuthenticationError("Tenant not found")

    user_id_raw = payload.get("sub")
    return CurrentUser(
        id=uuid.UUID(str(user_id_raw)) if user_id_raw else None,
        tenant_id=tenant_id,
        role=UserRole(str(payload["role"])),
    )


async def _event_generator(
    region_codes: list[str],
    svc: CarbonService,
    tenant_id: uuid.UUID,
) -> AsyncGenerator[str, None]:
    try:
        while True:
            now = datetime.now(UTC)
            for code in region_codes:
                reading = await svc.get_intensity(code, now)
                data = json.dumps({
                    "region": reading.region,
                    "gco2_per_kwh": reading.gco2_per_kwh,
                    "source": reading.source,
                    "at": reading.at.isoformat(),
                })
                yield f"data: {data}\n\n"
            log.debug(
                "sse.carbon.cycle",
                tenant_id=str(tenant_id),
                region_count=len(region_codes),
            )
            await asyncio.sleep(_POLL_INTERVAL)
    except asyncio.CancelledError:
        log.info("sse.carbon.disconnect", tenant_id=str(tenant_id))


@router.get("/carbon")
async def stream_carbon(
    user: CurrentUser = Depends(_resolve_sse_user),
    db: AsyncSession = Depends(get_unscoped_db),
    svc: CarbonService = Depends(get_carbon_service),
) -> StreamingResponse:
    result = await db.execute(select(Region).order_by(Region.code))
    regions = list(result.scalars().all())
    region_codes = [r.code for r in regions]

    log.info(
        "sse.carbon.start",
        tenant_id=str(user.tenant_id),
        region_count=len(region_codes),
    )

    return StreamingResponse(
        _event_generator(region_codes, svc, user.tenant_id),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
