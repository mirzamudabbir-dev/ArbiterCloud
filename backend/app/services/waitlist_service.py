import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.waitlist import WaitlistEntry


async def add_to_waitlist(
    email: str,
    source: str,
    db: AsyncSession,
) -> WaitlistEntry | dict[str, str]:
    email_lower = email.lower().strip()

    user_result = await db.execute(select(User).where(User.email == email_lower))
    if user_result.scalar_one_or_none() is not None:
        return {"status": "already_registered"}

    result = await db.execute(
        select(WaitlistEntry).where(WaitlistEntry.email == email_lower)
    )
    existing = result.scalar_one_or_none()
    if existing is not None:
        return existing

    entry = WaitlistEntry(
        id=uuid.uuid4(),
        email=email_lower,
        source=source,
        status="pending",
    )
    db.add(entry)
    await db.flush()
    return entry


async def list_waitlist(
    db: AsyncSession,
    status_filter: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> tuple[list[WaitlistEntry], int]:
    q = select(WaitlistEntry).order_by(WaitlistEntry.created_at.desc())
    count_q = select(func.count()).select_from(WaitlistEntry)

    if status_filter is not None:
        q = q.where(WaitlistEntry.status == status_filter)
        count_q = count_q.where(WaitlistEntry.status == status_filter)

    total_result = await db.execute(count_q)
    total = total_result.scalar_one()

    offset = (page - 1) * limit
    result = await db.execute(q.offset(offset).limit(limit))
    return list(result.scalars().all()), total


async def get_entry(entry_id: uuid.UUID, db: AsyncSession) -> WaitlistEntry | None:
    result = await db.execute(
        select(WaitlistEntry).where(WaitlistEntry.id == entry_id)
    )
    return result.scalar_one_or_none()


async def update_status(
    entry_id: uuid.UUID,
    status: str | None,
    notes: str | None,
    db: AsyncSession,
) -> WaitlistEntry | None:
    entry = await get_entry(entry_id, db)
    if entry is None:
        return None
    if status is not None:
        entry.status = status
    if notes is not None:
        entry.notes = notes
    await db.flush()
    await db.refresh(entry)
    return entry


async def delete_entry(entry_id: uuid.UUID, db: AsyncSession) -> bool:
    entry = await get_entry(entry_id, db)
    if entry is None:
        return False
    await db.delete(entry)
    await db.flush()
    return True


async def convert_to_invite(
    entry_id: uuid.UUID,
    admin_user_id: uuid.UUID,
    db: AsyncSession,
    redis: object,
) -> tuple[WaitlistEntry, str] | None:
    from app.services.invite_service import create_invite  # avoid circular at module level

    entry = await get_entry(entry_id, db)
    if entry is None:
        return None

    invite = await create_invite(
        admin_user_id=admin_user_id,
        db=db,
        redis=redis,  # type: ignore[arg-type]
        email=entry.email,
        tenant_id=None,
    )
    entry.status = "invited"
    entry.invited_at = datetime.now(UTC)
    await db.flush()
    await db.refresh(entry)  # reload server-side onupdate fields before sync model_validate
    return entry, invite.token
