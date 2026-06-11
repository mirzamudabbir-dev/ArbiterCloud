"""Unit tests for pod-sync scheduling job — interval-based enqueue logic (§IND-8)."""
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

from app.core.enums import TenantPlan
from app.jobs.pod_sync import enqueue_due_pod_syncs

_NOW = datetime(2026, 6, 11, 12, 0, tzinfo=UTC)


def _link(tenant_id: uuid.UUID, last_synced_at: datetime | None) -> MagicMock:
    link = MagicMock()
    link.tenant_id = tenant_id
    link.last_synced_at = last_synced_at
    return link


def _make_db(rows: list[tuple]) -> AsyncMock:  # type: ignore[type-arg]
    db = AsyncMock()
    result = MagicMock()
    result.all.return_value = rows
    db.execute.return_value = result
    return db


async def _run_with_db(db: AsyncMock) -> None:
    @asynccontextmanager
    async def _fake_session(tenant_id: uuid.UUID | None = None):  # type: ignore[no-untyped-def]
        yield db

    with (
        patch("app.jobs.pod_sync.get_session", _fake_session),
        patch("app.jobs.pod_sync.datetime") as mock_datetime,
        patch("app.jobs.pod_sync._enqueue_pod_sync") as enqueue_mock,
    ):
        mock_datetime.now.return_value = _NOW
        await enqueue_due_pod_syncs()
        return enqueue_mock


async def test_free_tier_not_due_before_30_minutes() -> None:
    tenant_id = uuid.uuid4()
    link = _link(tenant_id, last_synced_at=_NOW - timedelta(minutes=10))
    db = _make_db([(link, TenantPlan.FREE)])

    enqueue_mock = await _run_with_db(db)

    enqueue_mock.assert_not_called()


async def test_free_tier_due_after_30_minutes() -> None:
    tenant_id = uuid.uuid4()
    link = _link(tenant_id, last_synced_at=_NOW - timedelta(minutes=31))
    db = _make_db([(link, TenantPlan.FREE)])

    enqueue_mock = await _run_with_db(db)

    enqueue_mock.assert_called_once_with(tenant_id)


async def test_pro_tier_not_due_before_5_minutes() -> None:
    tenant_id = uuid.uuid4()
    link = _link(tenant_id, last_synced_at=_NOW - timedelta(minutes=4))
    db = _make_db([(link, TenantPlan.PRO)])

    enqueue_mock = await _run_with_db(db)

    enqueue_mock.assert_not_called()


async def test_pro_tier_due_after_5_minutes() -> None:
    tenant_id = uuid.uuid4()
    link = _link(tenant_id, last_synced_at=_NOW - timedelta(minutes=6))
    db = _make_db([(link, TenantPlan.PRO)])

    enqueue_mock = await _run_with_db(db)

    enqueue_mock.assert_called_once_with(tenant_id)


async def test_never_synced_link_is_always_due() -> None:
    tenant_id = uuid.uuid4()
    link = _link(tenant_id, last_synced_at=None)
    db = _make_db([(link, TenantPlan.ENTERPRISE)])

    enqueue_mock = await _run_with_db(db)

    enqueue_mock.assert_called_once_with(tenant_id)
