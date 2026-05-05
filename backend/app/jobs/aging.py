from datetime import UTC, datetime, timedelta

from sqlalchemy import update

from app.db.session import get_session
from app.models.catalog import EfficiencyProfile

_SIX_MONTHS = timedelta(days=182)
_AGING_FACTOR = 0.7


async def degrade_aged_profiles() -> None:
    cutoff = datetime.now(UTC) - _SIX_MONTHS
    async with get_session(tenant_id=None) as db:
        await db.execute(
            update(EfficiencyProfile)
            .where(EfficiencyProfile.last_validated_at < cutoff)
            .where(EfficiencyProfile.confidence_floor > 0.1)
            .values(confidence_floor=EfficiencyProfile.confidence_floor * _AGING_FACTOR)
        )
