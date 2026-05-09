"""RQ worker for attribution computation — joins workload costs to outcome events."""
import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import structlog

from app.db.session import get_session

log = structlog.get_logger()


def compute_attribution_job(metric_id_str: str, tenant_id_str: str) -> None:
    asyncio.run(_run(uuid.UUID(metric_id_str), uuid.UUID(tenant_id_str)))


async def _run(metric_id: uuid.UUID, tenant_id: uuid.UUID) -> None:
    log.info("attribution_worker_start", metric_id=metric_id, tenant_id=tenant_id)
    try:
        async with get_session(tenant_id=tenant_id) as db:
            from app.services.unit_economics_service import compute_and_persist_attribution

            # Compute yesterday's full UTC day
            today = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
            period_start = today - timedelta(days=1)
            period_end = today

            attribution = await compute_and_persist_attribution(
                metric_id=metric_id,
                period_start=period_start,
                period_end=period_end,
                tenant_id=tenant_id,
                db=db,
            )
            if attribution is not None:
                log.info(
                    "attribution_worker_complete",
                    metric_id=metric_id,
                    tenant_id=tenant_id,
                    cost_per_unit=attribution.cost_per_unit,
                    period_start=period_start.isoformat(),
                )
    except Exception:
        log.exception("attribution_worker_error", metric_id=metric_id, tenant_id=tenant_id)
