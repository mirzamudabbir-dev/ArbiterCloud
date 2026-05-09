"""HardwareRegistry — concurrent fan-out across all registered adapters (§5.5)."""
import asyncio

import structlog

from app.adapters.hardware.base import HardwareAdapter, HardwareUnit

log = structlog.get_logger()


class HardwareRegistry:
    """Aggregates hardware availability across all registered vendor adapters."""

    def __init__(self) -> None:
        self._adapters: list[HardwareAdapter] = []

    def register(self, adapter: HardwareAdapter) -> None:
        self._adapters.append(adapter)
        log.debug("hardware_adapter_registered", vendor=adapter.vendor)

    async def get_all_units(self, region: str) -> list[HardwareUnit]:
        """Fan out across all adapters concurrently; log and skip any that fail."""
        if not self._adapters:
            return []

        results = await asyncio.gather(
            *[a.get_available_units(region) for a in self._adapters],
            return_exceptions=True,
        )

        units: list[HardwareUnit] = []
        for adapter, result in zip(self._adapters, results):
            if isinstance(result, BaseException):
                log.error(
                    "hardware_adapter_failed",
                    vendor=adapter.vendor,
                    region=region,
                    error=str(result),
                )
                continue
            units.extend(result)

        log.debug("hardware_registry_units_fetched", region=region, total=len(units))
        return units
