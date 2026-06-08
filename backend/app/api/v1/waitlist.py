import structlog
from fastapi import APIRouter, Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import get_redis, get_unscoped_db
from app.schemas.waitlist import WaitlistSubmit, WaitlistSubmitResponse
from app.services import waitlist_service

log = structlog.get_logger()
router = APIRouter(prefix="/waitlist", tags=["waitlist"])

_RATE_LIMIT_KEY = "rl:waitlist:{ip}"
_RATE_LIMIT_MAX = 3
_RATE_LIMIT_WINDOW = 3600  # 1 hour


@router.post("", response_model=WaitlistSubmitResponse)
async def submit_waitlist(
    body: WaitlistSubmit,
    request: Request,
    db: AsyncSession = Depends(get_unscoped_db),
    redis: Redis = Depends(get_redis),  # type: ignore[type-arg]
) -> WaitlistSubmitResponse:
    client_ip = request.client.host if request.client else "unknown"
    rate_key = _RATE_LIMIT_KEY.format(ip=client_ip)

    count_bytes = await redis.get(rate_key)
    count = int(count_bytes) if count_bytes else 0
    if count >= _RATE_LIMIT_MAX:
        # Always return 200 — never reveal rate limit or email existence
        return WaitlistSubmitResponse(message="You're on the list. We'll be in touch.")

    pipe = redis.pipeline()
    pipe.incr(rate_key)
    pipe.expire(rate_key, _RATE_LIMIT_WINDOW)
    await pipe.execute()

    result = await waitlist_service.add_to_waitlist(
        email=str(body.email),
        source=body.source,
        db=db,
    )
    log.info("waitlist.submitted", email_domain=str(body.email).split("@")[-1], source=body.source)

    # Only notify for genuinely new entries (not duplicates or already-registered)
    if hasattr(result, "id"):
        from app.services.email_service import send_waitlist_notification
        send_waitlist_notification(str(body.email))

    return WaitlistSubmitResponse(message="You're on the list. We'll be in touch.")
