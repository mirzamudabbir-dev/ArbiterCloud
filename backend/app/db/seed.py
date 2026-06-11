"""Idempotent seed script for development and CI.

Run with:  python -m app.db.seed
Requires a running PostgreSQL instance with the migration applied.
"""
import asyncio
import json
import math
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_session
from app.models.carbon import CarbonIntensitySample, Region
from app.models.catalog import AIModel, EfficiencyProfile, Hardware

log = structlog.get_logger()

SEED_DIR = Path(__file__).parent.parent.parent / "seed"
REFERENCE_DATE = datetime(2026, 4, 4, 0, 0, 0, tzinfo=UTC)
DAYS = 30
BATCH_SIZE = 500


def _load(filename: str) -> list[dict[str, object]]:
    with open(SEED_DIR / filename) as f:
        return json.load(f)  # type: ignore[no-any-return]


async def seed_regions(session: AsyncSession) -> dict[str, uuid.UUID]:
    rows = _load("regions.json")
    region_ids: dict[str, uuid.UUID] = {}

    for row in rows:
        existing = await session.execute(
            select(Region).where(Region.code == row["code"])
        )
        region = existing.scalar_one_or_none()
        if region is None:
            region = Region(
                id=uuid.uuid4(),
                code=cast(str, row["code"]),
                name=cast(str, row["name"]),
                country=cast(str, row["country"]),
                grid_zone=cast(str, row["grid_zone"]),
                latitude=cast(float, row["latitude"]),
                longitude=cast(float, row["longitude"]),
                egress_cost_per_gb=cast(dict[str, object], row["egress_cost_per_gb"]),
                avg_gco2_per_kwh=cast(float, row["avg_gco2_per_kwh"]),
            )
            session.add(region)
            await session.flush()
            log.info("seeded region", code=row["code"])
        region_ids[cast(str, row["code"])] = region.id

    return region_ids


async def seed_hardware(session: AsyncSession) -> dict[str, uuid.UUID]:
    rows = _load("hardware.json")
    hw_ids: dict[str, uuid.UUID] = {}

    for row in rows:
        existing = await session.execute(
            select(Hardware).where(Hardware.model == row["model"])
        )
        hw = existing.scalar_one_or_none()
        if hw is None:
            hw = Hardware(
                id=uuid.uuid4(),
                vendor=cast(str, row["vendor"]),
                model=cast(str, row["model"]),
                tdp_watts=cast(int, row["tdp_watts"]),
                flops_fp16=cast(float, row["flops_fp16"]),
                flops_int8=cast(float, row["flops_int8"]),
                memory_gb=cast(int, row["memory_gb"]),
                memory_bandwidth_gbps=cast(float, row["memory_bandwidth_gbps"]),
                flops_class=cast(str, row["flops_class"]),
            )
            session.add(hw)
            await session.flush()
            log.info("seeded hardware", model=row["model"])
        hw_ids[cast(str, row["model"])] = hw.id

    return hw_ids


async def seed_models(session: AsyncSession) -> dict[str, uuid.UUID]:
    rows = _load("models.json")
    model_ids: dict[str, uuid.UUID] = {}

    for row in rows:
        existing = await session.execute(
            select(AIModel).where(AIModel.name == row["name"])
        )
        m = existing.scalar_one_or_none()
        if m is None:
            m = AIModel(
                id=uuid.uuid4(),
                name=cast(str, row["name"]),
                family=cast(str, row["family"]),
                architecture=cast(str, row["architecture"]),
                parameter_count=cast(int, row["parameter_count"]),
                framework=cast(str, row["framework"]),
                default_precision=cast(str, row["default_precision"]),
            )
            session.add(m)
            await session.flush()
            log.info("seeded model", name=row["name"])
        model_ids[cast(str, row["name"])] = m.id

    return model_ids


async def seed_efficiency_profiles(
    session: AsyncSession,
    model_ids: dict[str, uuid.UUID],
    hw_ids: dict[str, uuid.UUID],
) -> None:
    rows = _load("efficiency_profiles.json")
    now = datetime.now(tz=UTC)

    for row in rows:
        model_id = model_ids[cast(str, row["model_name"])]
        hardware_id = hw_ids[cast(str, row["hardware_model"])]
        existing = await session.execute(
            select(EfficiencyProfile).where(
                EfficiencyProfile.model_id == model_id,
                EfficiencyProfile.hardware_id == hardware_id,
                EfficiencyProfile.precision == row["precision"],
            )
        )
        if existing.scalar_one_or_none() is None:
            raw_url = row["source_url"]
            profile = EfficiencyProfile(
                id=uuid.uuid4(),
                model_id=model_id,
                hardware_id=hardware_id,
                precision=cast(str, row["precision"]),
                throughput_per_sec=cast(float, row["throughput_per_sec"]),
                avg_utilization=cast(float, row["avg_utilization"]),
                flops_per_watt=cast(float, row["flops_per_watt"]),
                confidence_floor=cast(float, row["confidence_floor"]),
                source=cast(str, row["source"]),
                source_url=cast(str, raw_url) if raw_url is not None else None,
                measured_at=now,
                last_validated_at=now,
            )
            session.add(profile)
            log.info(
                "seeded efficiency profile",
                model=row["model_name"],
                hardware=row["hardware_model"],
                precision=row["precision"],
            )


def _synthetic_gco2(base: float, hour: int, day: int) -> float:
    """Simulate diurnal + weekly variation around a regional average."""
    diurnal = math.sin(math.pi * hour / 12) * 0.15
    weekly = math.sin(math.pi * day / 3.5) * 0.05
    return round(base * (1.0 + diurnal + weekly), 2)


async def seed_carbon_intensity(
    session: AsyncSession,
    region_ids: dict[str, uuid.UUID],
    regions_raw: list[dict[str, object]],
) -> None:
    avg_by_code = {
        cast(str, r["code"]): cast(float, r["avg_gco2_per_kwh"])
        for r in regions_raw
    }

    result = await session.execute(text("SELECT COUNT(*) FROM carbon_intensity_samples"))
    count = result.scalar_one()
    if count and int(count) > 0:
        log.info("carbon intensity already seeded, skipping", existing_rows=count)
        return

    batch: list[CarbonIntensitySample] = []
    for day in range(DAYS):
        for hour in range(24):
            ts = REFERENCE_DATE + timedelta(days=day, hours=hour)
            for code, region_id in region_ids.items():
                base = avg_by_code[code]
                sample = CarbonIntensitySample(
                    id=uuid.uuid4(),
                    region_id=region_id,
                    timestamp=ts,
                    gco2_per_kwh=_synthetic_gco2(base, hour, day),
                    type="actual",
                    source="seed",
                )
                batch.append(sample)
                if len(batch) >= BATCH_SIZE:
                    session.add_all(batch)
                    await session.flush()
                    batch = []

    if batch:
        session.add_all(batch)
        await session.flush()

    total = DAYS * 24 * len(region_ids)
    log.info("seeded carbon intensity samples", total=total)


async def main() -> None:
    log.info("starting seed")
    regions_raw = _load("regions.json")

    async with get_session(tenant_id=None) as session:
        region_ids = await seed_regions(session)
        hw_ids = await seed_hardware(session)
        model_ids = await seed_models(session)
        await seed_efficiency_profiles(session, model_ids, hw_ids)
        await seed_carbon_intensity(session, region_ids, regions_raw)

    log.info("seed complete")


if __name__ == "__main__":
    asyncio.run(main())
