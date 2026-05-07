"""RQ worker: evaluate active policies against a completed WorkloadRun (§5.7)."""
import asyncio
import uuid
from datetime import datetime

import structlog
from sqlalchemy import select

from app.db.session import get_session
from app.models.workload import Workload, WorkloadRun
from app.services.policy.engine import evaluate_run_against_policies

log = structlog.get_logger()


def evaluate_policy_run_job(
    run_id_str: str,
    started_at_iso: str,
    tenant_id_str: str,
) -> None:
    """RQ entry point — evaluate active policies against a completed WorkloadRun."""
    asyncio.run(
        _run(
            run_id=uuid.UUID(run_id_str),
            started_at=datetime.fromisoformat(started_at_iso),
            tenant_id=uuid.UUID(tenant_id_str),
        )
    )


async def _run(run_id: uuid.UUID, started_at: datetime, tenant_id: uuid.UUID) -> None:
    async with get_session(tenant_id=tenant_id) as db:
        run_result = await db.execute(
            select(WorkloadRun).where(
                WorkloadRun.id == run_id,
                WorkloadRun.started_at == started_at,
                WorkloadRun.tenant_id == tenant_id,
            )
        )
        run = run_result.scalar_one_or_none()
        if run is None:
            log.warning("policy_worker_run_not_found", run_id=run_id, tenant_id=tenant_id)
            return

        workload_result = await db.execute(
            select(Workload).where(Workload.id == run.workload_id)
        )
        workload = workload_result.scalar_one_or_none()
        if workload is None:
            log.warning("policy_worker_workload_not_found", workload_id=run.workload_id)
            return

        evaluations = await evaluate_run_against_policies(run, workload, db)
        log.info(
            "policy_worker_complete",
            run_id=run_id,
            workload_id=workload.id,
            evaluation_count=len(evaluations),
        )
