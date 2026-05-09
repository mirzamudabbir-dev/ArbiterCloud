"""Hardware adapter layer — vendor-agnostic cloud inventory abstraction."""
from app.adapters.hardware.base import HardwareAdapter, HardwareUnit
from app.adapters.hardware.registry import HardwareRegistry

__all__ = ["HardwareAdapter", "HardwareUnit", "HardwareRegistry"]
