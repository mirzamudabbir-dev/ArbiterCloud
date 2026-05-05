"""Unit tests for CarbonService — mock adapter + mock Redis, no DB required."""
import json
from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.adapters.carbon.base import CarbonIntensityReading
from app.core.enums import CarbonIntensityType
from app.core.exceptions import NotFoundError
from app.services.carbon_service import CarbonService

_NOW = datetime(2024, 6, 1, 12, 0, 0, tzinfo=UTC)
_READING = CarbonIntensityReading(
    region="us-east-1",
    at=_NOW,
    gco2_per_kwh=380.0,
    source="static_csv",
    type=CarbonIntensityType.AVERAGE,
)
_PAYLOAD = json.dumps({
    "region": "us-east-1",
    "at": _NOW.isoformat(),
    "gco2_per_kwh": 380.0,
    "source": "static_csv",
    "type": "average",
})


def _make_service(
    *,
    adapter_reading: CarbonIntensityReading | None = None,
    adapter_error: Exception | None = None,
    cached: str | None = None,
    stale: str | None = None,
) -> tuple[MagicMock, AsyncMock, CarbonService]:
    adapter = MagicMock()
    if adapter_error:
        adapter.get_intensity.side_effect = adapter_error
    else:
        adapter.get_intensity.return_value = adapter_reading or _READING

    redis = AsyncMock()
    if stale is not None:
        redis.get.side_effect = [cached, stale]
    else:
        redis.get.return_value = cached

    return adapter, redis, CarbonService(adapter, redis)


async def test_cache_miss_calls_adapter_and_writes_two_keys() -> None:
    adapter, redis, svc = _make_service(cached=None)
    result = await svc.get_intensity("us-east-1", _NOW)

    assert result == _READING
    adapter.get_intensity.assert_called_once_with("us-east-1", _NOW)
    assert redis.setex.call_count == 2


async def test_cache_hit_does_not_call_adapter() -> None:
    adapter, redis, svc = _make_service(cached=_PAYLOAD)
    result = await svc.get_intensity("us-east-1", _NOW)

    adapter.get_intensity.assert_not_called()
    assert result.gco2_per_kwh == 380.0
    assert result.region == "us-east-1"


async def test_stale_fallback_on_adapter_error() -> None:
    adapter, redis, svc = _make_service(
        adapter_error=RuntimeError("provider down"),
        cached=None,
        stale=_PAYLOAD,
    )
    result = await svc.get_intensity("us-east-1", _NOW)

    assert result.gco2_per_kwh == 380.0
    assert result.source == "static_csv"


async def test_not_found_error_reraises_without_stale_check() -> None:
    adapter, redis, svc = _make_service(
        adapter_error=NotFoundError("Region 'nowhere' not found"),
        cached=None,
    )
    with pytest.raises(NotFoundError):
        await svc.get_intensity("nowhere", _NOW)

    # stale key must NOT be looked up for unknown regions
    assert redis.get.call_count == 1


async def test_adapter_error_with_no_stale_reraises() -> None:
    adapter, redis, svc = _make_service(
        adapter_error=RuntimeError("provider down"),
        cached=None,
        stale=None,
    )
    with pytest.raises(RuntimeError, match="provider down"):
        await svc.get_intensity("us-east-1", _NOW)
