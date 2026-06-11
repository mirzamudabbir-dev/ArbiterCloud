"""Unit tests for pod sync service — mock DB and adapter, no network (§IND-8)."""
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from app.adapters.compute_accounts.base import ExternalPod
from app.config import Settings
from app.core.enums import ExternalLinkStatus, ExternalProvider, TenantPlan
from app.core.security import encrypt_credential
from app.models.external_account import ExternalAccountLink
from app.models.tenant import Tenant
from app.services.pod_sync_service import sync_tenant_pods

_TENANT_ID = uuid.uuid4()
_LINK_ID = uuid.uuid4()
_SENTINEL_MODEL_ID = uuid.uuid4()
_NOW = datetime(2026, 6, 11, 12, 0, tzinfo=UTC)


def _link(
    last_synced_at: datetime | None = None, plan_status: str = ExternalLinkStatus.CONNECTED
) -> ExternalAccountLink:
    settings = Settings()
    link = MagicMock(spec=ExternalAccountLink)
    link.id = _LINK_ID
    link.tenant_id = _TENANT_ID
    link.provider = ExternalProvider.RUNPOD
    link.encrypted_credential = encrypt_credential("runpod-api-key", settings)
    link.status = plan_status
    link.last_synced_at = last_synced_at
    link.last_sync_error = None
    return link


def _tenant(plan: str = TenantPlan.PRO) -> Tenant:
    tenant = MagicMock(spec=Tenant)
    tenant.id = _TENANT_ID
    tenant.plan = plan
    return tenant


def _pod(
    external_id: str = "pod-1",
    status: str = "running",
    started_at: datetime | None = None,
    gpu_type: str = "NVIDIA A100",
    datacenter_id: str = "US-KS-2",
) -> ExternalPod:
    return ExternalPod(
        external_id=external_id,
        name=f"job-{external_id}",
        gpu_type=gpu_type,
        datacenter_id=datacenter_id,
        cost_per_hour=0.5,
        status=status,
        started_at=started_at,
    )


def _make_db(
    link: ExternalAccountLink | None, tenant: Tenant | None, workloads: list  # type: ignore[type-arg]
) -> AsyncMock:
    """Sequenced execute results: link, tenant, sentinel id, then one per pod workload lookup."""
    db = AsyncMock()
    queue = [link, tenant, _SENTINEL_MODEL_ID, *workloads]

    async def execute_side_effect(stmt):  # type: ignore[no-untyped-def]
        result = MagicMock()
        value = queue.pop(0)
        result.scalar_one.return_value = value
        result.scalar_one_or_none.return_value = value
        return result

    db.execute.side_effect = execute_side_effect
    db.add = MagicMock()
    db.flush = AsyncMock()
    return db


# ── no link ──────────────────────────────────────────────────────────────────


async def test_sync_returns_noop_when_no_link() -> None:
    db = _make_db(link=None, tenant=None, workloads=[])
    adapter = AsyncMock()

    result = await sync_tenant_pods(_TENANT_ID, db, adapter)

    assert result.synced == 0
    assert result.skipped == 0
    adapter.list_pods.assert_not_called()


# ── adapter failure ──────────────────────────────────────────────────────────


async def test_sync_marks_link_error_and_audits_on_adapter_failure() -> None:
    link = _link()
    db = _make_db(link=link, tenant=None, workloads=[])
    adapter = AsyncMock()
    adapter.list_pods.side_effect = Exception("upstream boom")

    result = await sync_tenant_pods(_TENANT_ID, db, adapter)

    assert result.synced == 0
    assert result.skipped == 0
    assert link.status == ExternalLinkStatus.ERROR
    assert link.last_sync_error is not None
    assert "upstream" in link.last_sync_error

    audit_log = db.add.call_args[0][0]
    assert audit_log.action == "integration.sync_failed"
    assert audit_log.resource_id == _LINK_ID
    assert "credential" not in audit_log.payload
    assert "runpod-api-key" not in str(audit_log.payload)


# ── new pod creates a workload ────────────────────────────────────────────────


async def test_sync_creates_workload_for_new_pod() -> None:
    link = _link(last_synced_at=_NOW - timedelta(hours=1))
    tenant = _tenant(plan=TenantPlan.PRO)
    pod = _pod(started_at=_NOW - timedelta(hours=1))
    db = _make_db(link=link, tenant=tenant, workloads=[None])
    adapter = AsyncMock()
    adapter.list_pods.return_value = [pod]

    with patch("app.services.pod_sync_service._enqueue_optimizer") as enqueue_mock:
        result = await sync_tenant_pods(_TENANT_ID, db, adapter)

    assert result.synced == 1
    assert result.skipped == 0

    created_workloads = [
        call.args[0]
        for call in db.add.call_args_list
        if type(call.args[0]).__name__ == "Workload"
    ]
    assert len(created_workloads) == 1
    workload = created_workloads[0]
    assert workload.external_ref == pod.external_id
    assert workload.model_id == _SENTINEL_MODEL_ID
    enqueue_mock.assert_called_once()


# ── re-sync appends a single WorkloadRun (idempotency) ────────────────────────


async def test_sync_appends_workload_run_for_running_pod() -> None:
    last_synced_at = _NOW - timedelta(hours=2)
    link = _link(last_synced_at=last_synced_at)
    tenant = _tenant(plan=TenantPlan.PRO)
    pod = _pod(started_at=None, status="running")
    existing_workload = MagicMock()
    existing_workload.id = uuid.uuid4()
    existing_workload.name = pod.name
    db = _make_db(link=link, tenant=tenant, workloads=[existing_workload])
    adapter = AsyncMock()
    adapter.list_pods.return_value = [pod]

    with patch("app.services.pod_sync_service._enqueue_optimizer") as enqueue_mock, patch(
        "app.services.pod_sync_service.datetime"
    ) as mock_datetime:
        mock_datetime.now.return_value = _NOW
        mock_datetime.max = datetime.max
        result = await sync_tenant_pods(_TENANT_ID, db, adapter)

    assert result.synced == 1
    enqueue_mock.assert_not_called()  # not a newly-created workload

    runs = [
        call.args[0]
        for call in db.add.call_args_list
        if type(call.args[0]).__name__ == "WorkloadRun"
    ]
    assert len(runs) == 1
    run = runs[0]
    assert run.started_at == last_synced_at
    assert run.finished_at == _NOW
    assert run.actual_cost_usd > 0


# ── free-tier cap ──────────────────────────────────────────────────────────────


async def test_sync_caps_free_tier_pods_and_reports_skipped() -> None:
    link = _link(last_synced_at=_NOW - timedelta(hours=1))
    tenant = _tenant(plan=TenantPlan.FREE)
    pods = [
        _pod(external_id=f"pod-{i}", started_at=_NOW - timedelta(hours=i + 1))
        for i in range(11)
    ]
    db = _make_db(link=link, tenant=tenant, workloads=[None] * 10)
    adapter = AsyncMock()
    adapter.list_pods.return_value = pods

    with patch("app.services.pod_sync_service._enqueue_optimizer"):
        result = await sync_tenant_pods(_TENANT_ID, db, adapter)

    assert result.synced == 10
    assert result.skipped == 1
