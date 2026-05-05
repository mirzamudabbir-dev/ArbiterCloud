"""Unit tests for StaticCsvAdapter — no DB, no Redis required."""
import csv
from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.adapters.carbon.static import StaticCsvAdapter
from app.core.enums import CarbonIntensityType
from app.core.exceptions import NotFoundError


@pytest.fixture
def csv_path(tmp_path: Path) -> Path:
    p = tmp_path / "regions.csv"
    with p.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["region_code", "gco2_per_kwh"])
        w.writerow(["us-east-1", "380.0"])
        w.writerow(["eu-north-1", "40.0"])
    return p


def test_get_intensity_correct_values(csv_path: Path) -> None:
    adapter = StaticCsvAdapter(csv_path=csv_path)
    now = datetime.now(UTC)
    reading = adapter.get_intensity("us-east-1", now)

    assert reading.region == "us-east-1"
    assert reading.gco2_per_kwh == 380.0
    assert reading.source == "static_csv"
    assert reading.type == CarbonIntensityType.AVERAGE
    assert reading.at == now


def test_get_intensity_eu_north_value(csv_path: Path) -> None:
    adapter = StaticCsvAdapter(csv_path=csv_path)
    reading = adapter.get_intensity("eu-north-1", datetime.now(UTC))
    assert reading.gco2_per_kwh == 40.0


def test_get_intensity_unknown_region_raises_not_found(csv_path: Path) -> None:
    adapter = StaticCsvAdapter(csv_path=csv_path)
    with pytest.raises(NotFoundError):
        adapter.get_intensity("nowhere", datetime.now(UTC))


def test_list_regions_returns_all_codes(csv_path: Path) -> None:
    adapter = StaticCsvAdapter(csv_path=csv_path)
    assert set(adapter.list_regions()) == {"us-east-1", "eu-north-1"}
