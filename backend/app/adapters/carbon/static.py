import csv
from datetime import datetime
from pathlib import Path

from app.adapters.carbon.base import AbstractCarbonAdapter, CarbonIntensityReading
from app.core.enums import CarbonIntensityType
from app.core.exceptions import NotFoundError


class StaticCsvAdapter(AbstractCarbonAdapter):
    def __init__(self, csv_path: Path) -> None:
        self._data: dict[str, float] = {}
        with csv_path.open(newline="") as f:
            for row in csv.DictReader(f):
                self._data[row["region_code"]] = float(row["gco2_per_kwh"])

    def get_intensity(self, region: str, at: datetime) -> CarbonIntensityReading:
        if region not in self._data:
            raise NotFoundError(f"Region '{region}' not found")
        return CarbonIntensityReading(
            region=region,
            at=at,
            gco2_per_kwh=self._data[region],
            source="static_csv",
            type=CarbonIntensityType.AVERAGE,
        )

    def list_regions(self) -> list[str]:
        return list(self._data.keys())
