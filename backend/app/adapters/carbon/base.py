from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from app.core.enums import CarbonIntensityType


@dataclass(frozen=True)
class CarbonIntensityReading:
    region: str
    at: datetime
    gco2_per_kwh: float
    source: str
    type: CarbonIntensityType


class AbstractCarbonAdapter(ABC):
    @abstractmethod
    def get_intensity(self, region: str, at: datetime) -> CarbonIntensityReading: ...

    @abstractmethod
    def list_regions(self) -> list[str]: ...
