"""Abstract base for hardware adapters — vendor-agnostic cloud inventory (§5.5)."""
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class HardwareUnit:
    """A single schedulable hardware unit in a specific region."""

    id: str             # vendor-scoped, e.g. "nvidia:a100-80gb:us-east-1"
    vendor: str
    model: str
    region: str         # already region-specific (unlike DB Hardware which is global)
    available: bool
    price_per_hour: float
    flops_fp16: float   # TFLOPS
    tdp_watts: int


class HardwareAdapter(ABC):
    """Abstract base all cloud hardware adapters must implement."""

    vendor: str

    @abstractmethod
    async def get_available_units(self, region: str) -> list[HardwareUnit]:
        """Return all available units for this vendor in the given region."""
        ...

    @abstractmethod
    async def get_price_per_hour(self, unit_id: str, region: str) -> float:
        """Return current spot/on-demand price for a specific unit."""
        ...

    @abstractmethod
    def get_flops_class(self, unit_id: str) -> str:
        """Return a human-readable performance tier for a unit, e.g. 'high', 'mid', 'low'."""
        ...
