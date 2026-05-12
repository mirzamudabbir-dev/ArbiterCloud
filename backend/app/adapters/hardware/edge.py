"""Edge hardware adapter — surfaces on-prem edge nodes as zero-cost candidates (Feature 5)."""
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.adapters.hardware.base import HardwareAdapter, HardwareUnit
from app.models.edge import EdgeNode

log = structlog.get_logger()


class EdgeHardwareAdapter(HardwareAdapter):
    """Returns available on-prem edge nodes for the current tenant's region.

    price_per_hour is always 0.0 — edge hardware is a sunk cost, which makes
    it highly attractive to the optimizer on the cost axis.
    """

    vendor = "edge"

    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._flops_cache: dict[str, float] = {}

    async def get_available_units(self, region: str) -> list[HardwareUnit]:
        """Return one HardwareUnit per hardware-profile entry on each online node in region."""
        log.debug("edge_adapter.get_available_units", region=region)

        result = await self._db.execute(
            select(EdgeNode)
            .where(EdgeNode.status == "online")
            .where(EdgeNode.region_code == region)
        )
        nodes = list(result.scalars().all())

        units: list[HardwareUnit] = []
        for node in nodes:
            for entry in (node.hardware_profile or []):
                if not isinstance(entry, dict):
                    continue
                flops = float(entry.get("flops_fp16", 0.0))
                unit_id = f"edge:{node.id}:{entry.get('model', 'unknown')}:{region}"
                self._flops_cache[unit_id] = flops
                units.append(
                    HardwareUnit(
                        id=unit_id,
                        vendor="edge",
                        model=str(entry.get("model", "unknown")),
                        region=region,
                        available=True,
                        price_per_hour=0.0,
                        flops_fp16=flops,
                        tdp_watts=int(entry.get("tdp_watts", 300)),
                    )
                )

        log.debug("edge_adapter.units_found", region=region, count=len(units))
        return units

    async def get_price_per_hour(self, unit_id: str, region: str) -> float:
        return 0.0

    def get_flops_class(self, unit_id: str) -> str:
        flops = self._flops_cache.get(unit_id, 0.0)
        if flops >= 300.0:
            return "high"
        if flops >= 100.0:
            return "mid"
        return "low"
