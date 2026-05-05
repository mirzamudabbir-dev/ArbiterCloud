"""Shared fixtures for integration tests."""
import uuid
from collections.abc import AsyncGenerator

import httpx
import pytest

from app.db.session import get_session
from app.models.catalog import AIModel


@pytest.fixture
async def client() -> AsyncGenerator[httpx.AsyncClient, None]:
    from app.main import app

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as c:
        yield c


@pytest.fixture
async def tmp_model_id() -> uuid.UUID:
    """Insert a throwaway AIModel row and return its id."""
    mid = uuid.uuid4()
    async with get_session(tenant_id=None) as session:
        model = AIModel(
            id=mid,
            name=f"test-model-{mid}",
            family="test",
            architecture="transformer",
            parameter_count=1_000_000,
            framework="pytorch",
            default_precision="fp16",
        )
        session.add(model)
    return mid
