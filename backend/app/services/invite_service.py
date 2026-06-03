import secrets
import uuid
from datetime import UTC, datetime, timedelta

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.invite import Invite

_INVITE_TTL_DAYS = 7
_REDIS_PREFIX = "invite:"


async def create_invite(
    admin_user_id: uuid.UUID,
    db: AsyncSession,
    redis: Redis,  # type: ignore[type-arg]
    email: str | None = None,
    tenant_id: uuid.UUID | None = None,
) -> Invite:
    token = secrets.token_hex(32)
    expires_at = datetime.now(UTC) + timedelta(days=_INVITE_TTL_DAYS)
    invite = Invite(
        id=uuid.uuid4(),
        tenant_id=tenant_id,
        email=email,
        token=token,
        created_by=admin_user_id,
        expires_at=expires_at,
    )
    db.add(invite)
    await db.flush()
    ttl_seconds = int(timedelta(days=_INVITE_TTL_DAYS).total_seconds())
    await redis.set(f"{_REDIS_PREFIX}{token}", str(invite.id), ex=ttl_seconds)
    return invite


async def validate_invite(
    token: str, db: AsyncSession, redis: Redis  # type: ignore[type-arg]
) -> Invite | None:
    """Return the Invite if valid, None otherwise.

    DB is authoritative. Redis is a fast-path hint; a cold Redis does NOT
    invalidate a legitimately pending invite — we fall back and re-warm.
    """
    result = await db.execute(select(Invite).where(Invite.token == token))
    invite = result.scalar_one_or_none()
    if invite is None:
        return None
    now = datetime.now(UTC)
    expires = invite.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if expires < now or invite.used_by is not None or invite.revoked_at is not None:
        return None
    # Re-warm Redis if the key went cold (e.g. Redis restart)
    if await redis.get(f"{_REDIS_PREFIX}{token}") is None:
        ttl_seconds = int((expires - now).total_seconds())
        if ttl_seconds > 0:
            await redis.set(f"{_REDIS_PREFIX}{token}", str(invite.id), ex=ttl_seconds)
    return invite


async def consume_invite(
    token: str,
    user_id: uuid.UUID,
    db: AsyncSession,
    redis: Redis,  # type: ignore[type-arg]
) -> None:
    result = await db.execute(select(Invite).where(Invite.token == token))
    invite = result.scalar_one_or_none()
    if invite is not None:
        invite.used_by = user_id
        invite.used_at = datetime.now(UTC)
    await redis.delete(f"{_REDIS_PREFIX}{token}")


async def list_invites(
    db: AsyncSession,
    page: int = 1,
    limit: int = 50,
    status_filter: str | None = None,
) -> tuple[list[Invite], int]:
    count_q = select(func.count()).select_from(Invite)
    q = select(Invite).order_by(Invite.created_at.desc())
    now = datetime.now(UTC)

    if status_filter == "used":
        q = q.where(Invite.used_by.isnot(None))
        count_q = count_q.where(Invite.used_by.isnot(None))
    elif status_filter == "revoked":
        q = q.where(Invite.revoked_at.isnot(None))
        count_q = count_q.where(Invite.revoked_at.isnot(None))
    elif status_filter == "expired":
        q = q.where(
            Invite.used_by.is_(None),
            Invite.revoked_at.is_(None),
            Invite.expires_at < now,
        )
        count_q = count_q.where(
            Invite.used_by.is_(None),
            Invite.revoked_at.is_(None),
            Invite.expires_at < now,
        )
    elif status_filter == "pending":
        q = q.where(
            Invite.used_by.is_(None),
            Invite.revoked_at.is_(None),
            Invite.expires_at >= now,
        )
        count_q = count_q.where(
            Invite.used_by.is_(None),
            Invite.revoked_at.is_(None),
            Invite.expires_at >= now,
        )

    total_result = await db.execute(count_q)
    total = total_result.scalar_one()

    offset = (page - 1) * limit
    result = await db.execute(q.offset(offset).limit(limit))
    return list(result.scalars().all()), total


async def revoke_invite(
    token: str,
    db: AsyncSession,
    redis: Redis,  # type: ignore[type-arg]
) -> Invite | None:
    """Mark invite as revoked. Returns the invite, or None if not found."""
    result = await db.execute(select(Invite).where(Invite.token == token))
    invite = result.scalar_one_or_none()
    if invite is None:
        return None
    invite.revoked_at = datetime.now(UTC)
    await db.flush()
    await redis.delete(f"{_REDIS_PREFIX}{token}")
    return invite
