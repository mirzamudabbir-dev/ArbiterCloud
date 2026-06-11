"""Abstract base for compute-account adapters — read-only pod sync (§IND-7).

Distinct from `app/adapters/hardware/` (public catalog adapters): these read
a *specific tenant's* rented instances using *their* credential.
Provider-agnostic from the start — RunPod ships first, with Vast.ai, Lambda
Labs, Paperspace, CoreWeave etc. as future siblings of `runpod.py`.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True)
class ExternalPod:
    """A single rented instance ("pod") in a tenant's external compute account."""

    external_id: str
    name: str
    gpu_type: str
    datacenter_id: str
    cost_per_hour: float
    status: Literal["running", "stopped", "exited"]
    started_at: datetime | None


class ComputeAccountAdapter(ABC):
    """Abstract base all compute-account (pod sync) adapters must implement."""

    provider: str

    @abstractmethod
    async def list_pods(self, credential: str) -> list[ExternalPod]:
        """Return all pods in the account identified by `credential`."""
        ...

    @abstractmethod
    async def validate_credential(self, credential: str) -> str | None:
        """Return the external account id if the credential is valid, else None."""
        ...
