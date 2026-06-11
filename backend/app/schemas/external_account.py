import uuid
from datetime import datetime

from pydantic import BaseModel


class RunPodConnectRequest(BaseModel):
    api_key: str


class ExternalAccountLinkRead(BaseModel):
    model_config = {"from_attributes": True}

    id: uuid.UUID
    provider: str
    external_account_id: str
    status: str
    last_synced_at: datetime | None
    last_sync_error: str | None
    pod_count: int
