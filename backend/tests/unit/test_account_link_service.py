"""Unit tests for account_link_service — connect/revoke/sync (§IND-9)."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.core.enums import ExternalLinkStatus, ExternalProvider
from app.core.exceptions import ExternalCredentialInvalidError, NotFoundError
from app.models.external_account import ExternalAccountLink
from app.services.account_link_service import (
    connect_runpod,
    revoke_runpod,
    trigger_sync,
)

_TENANT_ID = uuid.uuid4()
_USER_ID = uuid.uuid4()
_LINK_ID = uuid.uuid4()


def _make_db(existing_link: ExternalAccountLink | None) -> AsyncMock:
    db = AsyncMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = existing_link
    db.execute.return_value = result
    db.add = MagicMock()

    async def flush() -> None:
        if existing_link is None and db.add.call_args_list:
            added = db.add.call_args_list[0][0][0]
            if isinstance(added, ExternalAccountLink) and added.id is None:
                added.id = _LINK_ID

    db.flush = AsyncMock(side_effect=flush)
    return db


def _link(status: str = ExternalLinkStatus.CONNECTED) -> MagicMock:
    link = MagicMock(spec=ExternalAccountLink)
    link.id = _LINK_ID
    link.tenant_id = _TENANT_ID
    link.provider = ExternalProvider.RUNPOD
    link.status = status
    link.encrypted_credential = "encrypted-old"
    link.external_account_id = "old-account-id"
    link.last_sync_error = "previous error"
    return link


# ── connect_runpod ─────────────────────────────────────────────────────────────


async def test_connect_runpod_raises_on_invalid_credential() -> None:
    db = _make_db(existing_link=None)
    adapter = AsyncMock()
    adapter.validate_credential.return_value = None

    with pytest.raises(ExternalCredentialInvalidError):
        await connect_runpod(_TENANT_ID, _USER_ID, "bad-key", db, adapter)


async def test_connect_runpod_creates_new_link_and_audits() -> None:
    db = _make_db(existing_link=None)
    adapter = AsyncMock()
    adapter.validate_credential.return_value = "runpod-account-123"

    with patch("app.services.account_link_service._enqueue_pod_sync") as enqueue_mock:
        link = await connect_runpod(_TENANT_ID, _USER_ID, "good-key", db, adapter)

    assert link.external_account_id == "runpod-account-123"
    assert link.status == ExternalLinkStatus.CONNECTED
    assert link.tenant_id == _TENANT_ID

    audit_calls = [
        call.args[0]
        for call in db.add.call_args_list
        if type(call.args[0]).__name__ == "AuditLog"
    ]
    assert len(audit_calls) == 1
    assert audit_calls[0].action == "integration.connected"
    enqueue_mock.assert_called_once_with(_TENANT_ID)


async def test_connect_runpod_updates_existing_link() -> None:
    existing = _link(status=ExternalLinkStatus.ERROR)
    db = _make_db(existing_link=existing)
    adapter = AsyncMock()
    adapter.validate_credential.return_value = "runpod-account-456"

    with patch("app.services.account_link_service._enqueue_pod_sync"):
        link = await connect_runpod(_TENANT_ID, _USER_ID, "new-key", db, adapter)

    assert link is existing
    assert link.external_account_id == "runpod-account-456"
    assert link.status == ExternalLinkStatus.CONNECTED
    assert link.last_sync_error is None
    assert link.encrypted_credential != "encrypted-old"


# ── revoke_runpod ────────────────────────────────────────────────────────────


async def test_revoke_runpod_clears_credential_and_audits() -> None:
    existing = _link()
    db = _make_db(existing_link=existing)

    await revoke_runpod(_TENANT_ID, _USER_ID, db)

    assert existing.status == ExternalLinkStatus.REVOKED
    assert existing.encrypted_credential == ""

    audit_calls = [
        call.args[0]
        for call in db.add.call_args_list
        if type(call.args[0]).__name__ == "AuditLog"
    ]
    assert len(audit_calls) == 1
    assert audit_calls[0].action == "integration.revoked"


async def test_revoke_runpod_raises_not_found_when_no_link() -> None:
    db = _make_db(existing_link=None)

    with pytest.raises(NotFoundError):
        await revoke_runpod(_TENANT_ID, _USER_ID, db)


# ── trigger_sync ─────────────────────────────────────────────────────────────


async def test_trigger_sync_enqueues_job() -> None:
    existing = _link()
    db = _make_db(existing_link=existing)

    with patch("app.services.account_link_service._enqueue_pod_sync") as enqueue_mock:
        await trigger_sync(_TENANT_ID, db)

    enqueue_mock.assert_called_once_with(_TENANT_ID)


async def test_trigger_sync_raises_not_found_when_no_link() -> None:
    db = _make_db(existing_link=None)

    with pytest.raises(NotFoundError):
        await trigger_sync(_TENANT_ID, db)
