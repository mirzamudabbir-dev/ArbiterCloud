"""Unit tests for sse.py — mocked CarbonService and DB, no real connections."""
import asyncio
import json
import uuid
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.adapters.carbon.base import CarbonIntensityReading
from app.api.v1.sse import _event_generator, _resolve_sse_user
from app.core.enums import CarbonIntensityType, UserRole
from app.core.exceptions import AuthenticationError
from app.services.carbon_service import CarbonService

_TENANT_ID = uuid.uuid4()
_USER_ID = uuid.uuid4()
_NOW = datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC)

_VALID_PAYLOAD = {
    "sub": str(_USER_ID),
    "tenant_id": str(_TENANT_ID),
    "role": "engineer",
    "type": "access",
}

_READING = CarbonIntensityReading(
    region="us-east-1",
    at=_NOW,
    gco2_per_kwh=250.0,
    source="static_csv",
    type=CarbonIntensityType.AVERAGE,
)


def _make_mock_db(tenant_found: bool = True) -> AsyncMock:
    """Returns an AsyncMock mimicking the SQLAlchemy async session."""
    db = AsyncMock()
    if tenant_found:
        tenant = MagicMock()
        tenant.id = _TENANT_ID
    else:
        tenant = None
    result = MagicMock()
    result.scalar_one_or_none.return_value = tenant
    db.execute.return_value = result
    return db


def _make_svc(*readings: CarbonIntensityReading) -> CarbonService:
    svc = MagicMock(spec=CarbonService)
    svc.get_intensity = AsyncMock(side_effect=list(readings) or [_READING])
    return svc


# ---------------------------------------------------------------------------
# _resolve_sse_user
# ---------------------------------------------------------------------------

class TestResolveSSEUser:
    async def test_bearer_header_accepted(self) -> None:
        creds = MagicMock()
        creds.credentials = "tok"
        db = _make_mock_db()

        with patch("app.api.v1.sse.decode_token", return_value=_VALID_PAYLOAD):
            user = await _resolve_sse_user(credentials=creds, token=None, db=db)

        assert user.tenant_id == _TENANT_ID
        assert user.role == UserRole.ENGINEER

    async def test_query_param_token_accepted(self) -> None:
        db = _make_mock_db()

        with patch("app.api.v1.sse.decode_token", return_value=_VALID_PAYLOAD):
            user = await _resolve_sse_user(credentials=None, token="tok", db=db)

        assert user.tenant_id == _TENANT_ID

    async def test_bearer_takes_precedence_over_query_param(self) -> None:
        creds = MagicMock()
        creds.credentials = "header-tok"
        db = _make_mock_db()

        with patch("app.api.v1.sse.decode_token", return_value=_VALID_PAYLOAD) as mock_dt:
            await _resolve_sse_user(credentials=creds, token="query-tok", db=db)

        mock_dt.assert_called_once()
        called_token = mock_dt.call_args[0][0]
        assert called_token == "header-tok"

    async def test_no_credentials_raises(self) -> None:
        db = _make_mock_db()
        with pytest.raises(AuthenticationError, match="No credentials provided"):
            await _resolve_sse_user(credentials=None, token=None, db=db)

    async def test_wrong_token_type_raises(self) -> None:
        db = _make_mock_db()
        refresh_payload = {**_VALID_PAYLOAD, "type": "refresh"}

        with patch("app.api.v1.sse.decode_token", return_value=refresh_payload):
            with pytest.raises(AuthenticationError, match="Expected an access token"):
                await _resolve_sse_user(credentials=None, token="tok", db=db)

    async def test_tenant_not_found_raises(self) -> None:
        db = _make_mock_db(tenant_found=False)

        with patch("app.api.v1.sse.decode_token", return_value=_VALID_PAYLOAD):
            with pytest.raises(AuthenticationError, match="Tenant not found"):
                await _resolve_sse_user(credentials=None, token="tok", db=db)

    async def test_returns_none_user_id_when_sub_absent(self) -> None:
        payload_no_sub = {k: v for k, v in _VALID_PAYLOAD.items() if k != "sub"}
        db = _make_mock_db()

        with patch("app.api.v1.sse.decode_token", return_value=payload_no_sub):
            user = await _resolve_sse_user(credentials=None, token="tok", db=db)

        assert user.id is None


# ---------------------------------------------------------------------------
# _event_generator
# ---------------------------------------------------------------------------

class TestEventGenerator:
    async def test_emits_sse_format(self) -> None:
        svc = _make_svc(_READING, _READING)
        gen = _event_generator(["us-east-1"], svc, _TENANT_ID)

        first = await gen.__anext__()

        assert first.startswith("data: ")
        assert first.endswith("\n\n")
        body = json.loads(first[len("data: "):].strip())
        assert body["region"] == "us-east-1"
        assert body["gco2_per_kwh"] == 250.0
        assert "at" in body
        assert "source" in body

    async def test_cancelled_error_exits_cleanly(self) -> None:
        async def _slow_intensity(*_: object, **__: object) -> CarbonIntensityReading:
            await asyncio.sleep(60)
            return _READING

        svc = MagicMock(spec=CarbonService)
        svc.get_intensity = _slow_intensity

        gen = _event_generator(["us-east-1"], svc, _TENANT_ID)
        task = asyncio.create_task(_collect_one(gen))
        await asyncio.sleep(0)
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass  # expected — generator propagated cancel

    async def test_emits_one_event_per_region(self) -> None:
        r1 = CarbonIntensityReading(
            "eu-west-1", _NOW, 90.0, "static_csv", CarbonIntensityType.AVERAGE
        )
        r2 = CarbonIntensityReading(
            "ap-southeast-1", _NOW, 420.0, "static_csv", CarbonIntensityType.AVERAGE
        )
        svc = _make_svc(r1, r2)

        with patch("app.api.v1.sse.asyncio.sleep", new_callable=AsyncMock):
            gen = _event_generator(["eu-west-1", "ap-southeast-1"], svc, _TENANT_ID)
            events = []
            async for ev in gen:
                events.append(json.loads(ev[len("data: "):].strip()))
                if len(events) == 2:
                    break

        assert {e["region"] for e in events} == {"eu-west-1", "ap-southeast-1"}


async def _collect_one(gen: object) -> None:
    async for _ in gen:  # type: ignore[attr-defined]
        break
