import json
from datetime import datetime

import structlog

from app.adapters.carbon.base import AbstractCarbonAdapter, CarbonIntensityReading
from app.core.enums import CarbonIntensityType
from app.core.exceptions import NotFoundError

log = structlog.get_logger()

_MAIN_TTL = 300
_STALE_TTL = 3600


def _cache_key(region: str, at: datetime) -> str:
    return f"carbon:{region}:{at.strftime('%Y%m%d%H')}"


def _stale_key(region: str) -> str:
    return f"carbon:{region}:latest"


def _serialize(reading: CarbonIntensityReading) -> str:
    return json.dumps({
        "region": reading.region,
        "at": reading.at.isoformat(),
        "gco2_per_kwh": reading.gco2_per_kwh,
        "source": reading.source,
        "type": reading.type.value,
    })


def _deserialize(payload: str) -> CarbonIntensityReading:
    data = json.loads(payload)
    return CarbonIntensityReading(
        region=data["region"],
        at=datetime.fromisoformat(data["at"]),
        gco2_per_kwh=data["gco2_per_kwh"],
        source=data["source"],
        type=CarbonIntensityType(data["type"]),
    )


class CarbonService:
    def __init__(self, adapter: AbstractCarbonAdapter, redis: object) -> None:
        self._adapter = adapter
        self._redis = redis

    async def get_intensity(self, region: str, at: datetime) -> CarbonIntensityReading:
        key = _cache_key(region, at)

        cached = await self._redis.get(key)  # type: ignore[attr-defined]
        if cached is not None:
            log.info("carbon_cache_hit", region=region)
            return _deserialize(cached)

        log.info("carbon_cache_miss", region=region)

        try:
            reading = self._adapter.get_intensity(region, at)
        except NotFoundError:
            raise
        except Exception as exc:
            stale = await self._redis.get(_stale_key(region))  # type: ignore[attr-defined]
            if stale is not None:
                log.warning("carbon_stale_cache_fallback", region=region)
                return _deserialize(stale)
            raise exc

        payload = _serialize(reading)
        await self._redis.setex(key, _MAIN_TTL, payload)  # type: ignore[attr-defined]
        await self._redis.setex(_stale_key(region), _STALE_TTL, payload)  # type: ignore[attr-defined]
        return reading
