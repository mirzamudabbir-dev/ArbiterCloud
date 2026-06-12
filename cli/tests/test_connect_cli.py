"""CLI tests for `carbonctl connect` and `carbonctl pods sync` — fully offline."""
from __future__ import annotations

import uuid
from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from carbon_sdk import CarbonSDKError, ExternalAccountLinkRead
from carbonctl.main import app

runner = CliRunner()

_LINK_ID = uuid.UUID("33333333-3333-3333-3333-333333333333")

_LINK = ExternalAccountLinkRead(
    id=_LINK_ID,
    provider="runpod",
    external_account_id="runpod-acct-1",
    status="connected",
    last_synced_at=None,
    last_sync_error=None,
    pod_count=2,
)


def _make_client(**overrides: object) -> MagicMock:
    mock = MagicMock()
    mock.__enter__ = lambda s: mock
    mock.__exit__ = MagicMock(return_value=False)
    mock.connect_runpod.return_value = _LINK
    mock.get_runpod_link.return_value = _LINK
    for attr, val in overrides.items():
        setattr(mock, attr, val)
    return mock


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CARBONCTL_API_KEY", "test-key")
    monkeypatch.setenv("CARBONCTL_BASE_URL", "http://localhost:8000")


def test_connect_runpod_success() -> None:
    with patch("carbonctl.commands.connect.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["connect", "runpod", "--api-key", "rp-key-123"])
    assert result.exit_code == 0, result.output
    assert "connected" in result.output
    assert "runpod-acct-1" in result.output


def test_connect_status_connected() -> None:
    with patch("carbonctl.commands.connect.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["connect", "status"])
    assert result.exit_code == 0, result.output
    assert "runpod-acct-1" in result.output
    assert "2" in result.output


def test_connect_status_not_connected() -> None:
    mock = _make_client()
    mock.get_runpod_link.side_effect = CarbonSDKError(
        status=404, title="Not Found", detail="No RunPod account link found"
    )
    with patch("carbonctl.commands.connect.CarbonClient", return_value=mock):
        result = runner.invoke(app, ["connect", "status"])
    assert result.exit_code == 0, result.output
    assert "No RunPod account connected" in result.output


def test_pods_sync() -> None:
    with patch("carbonctl.commands.pods.CarbonClient", return_value=_make_client()):
        result = runner.invoke(app, ["pods", "sync"])
    assert result.exit_code == 0, result.output
    assert "Sync enqueued" in result.output
