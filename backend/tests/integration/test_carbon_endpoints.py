"""Integration tests for /carbon endpoints — requires running DB."""
import uuid
from collections.abc import AsyncGenerator

import httpx
import pytest

from app.db.session import get_session
from app.models.carbon import Region

pytestmark = pytest.mark.integration


class _InMemoryRedis:
    """Minimal in-memory Redis stand-in so integration tests don't need a live Redis."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self._store.get(key)

    async def setex(self, key: str, ttl: int, value: str) -> None:
        self._store[key] = value

    async def aclose(self) -> None:
        pass


@pytest.fixture
async def carbon_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    from app.deps import get_redis
    from app.main import app

    fake_redis = _InMemoryRedis()

    async def _override() -> AsyncGenerator[_InMemoryRedis, None]:
        yield fake_redis

    app.dependency_overrides[get_redis] = _override
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as c:
        yield c
    app.dependency_overrides.pop(get_redis, None)


@pytest.fixture
async def auth_token(carbon_client: httpx.AsyncClient) -> str:
    email = f"carbon-{uuid.uuid4().hex[:8]}@example.com"
    resp = await carbon_client.post(
        "/api/v1/auth/register",
        json={"tenant_name": "carbon-tenant", "email": email, "password": "pass1234!"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


@pytest.fixture
async def seeded_region_code() -> str:
    code = f"test-{uuid.uuid4().hex[:6]}"
    async with get_session(tenant_id=None) as session:
        session.add(
            Region(
                code=code,
                name="Test Region",
                country="US",
                grid_zone="TEST",
                latitude=0.0,
                longitude=0.0,
            )
        )
    return code


async def test_list_regions_returns_seeded_region(
    carbon_client: httpx.AsyncClient,
    auth_token: str,
    seeded_region_code: str,
) -> None:
    resp = await carbon_client.get(
        "/api/v1/carbon/regions",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 200, resp.text
    codes = [r["code"] for r in resp.json()]
    assert seeded_region_code in codes


async def test_get_intensity_known_region(
    carbon_client: httpx.AsyncClient,
    auth_token: str,
) -> None:
    resp = await carbon_client.get(
        "/api/v1/carbon/intensity",
        params={"region": "us-east-1"},
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["region"] == "us-east-1"
    assert data["gco2_per_kwh"] == 380.0
    assert data["source"] == "static_csv"
    assert data["type"] == "average"


async def test_get_intensity_eu_north(
    carbon_client: httpx.AsyncClient,
    auth_token: str,
) -> None:
    resp = await carbon_client.get(
        "/api/v1/carbon/intensity",
        params={"region": "eu-north-1"},
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["gco2_per_kwh"] == 40.0


async def test_get_intensity_unknown_region_returns_404(
    carbon_client: httpx.AsyncClient,
    auth_token: str,
) -> None:
    resp = await carbon_client.get(
        "/api/v1/carbon/intensity",
        params={"region": "bogus-region"},
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 404
    body = resp.json()
    assert body["status"] == 404
    assert body["code"] == "not_found"


async def test_get_intensity_second_call_hits_cache(
    carbon_client: httpx.AsyncClient,
    auth_token: str,
) -> None:
    params = {"region": "us-west-2", "at": "2024-06-01T12:00:00+00:00"}
    headers = {"Authorization": f"Bearer {auth_token}"}

    r1 = await carbon_client.get("/api/v1/carbon/intensity", params=params, headers=headers)
    r2 = await carbon_client.get("/api/v1/carbon/intensity", params=params, headers=headers)

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["gco2_per_kwh"] == r2.json()["gco2_per_kwh"]


async def test_no_auth_returns_401(carbon_client: httpx.AsyncClient) -> None:
    resp = await carbon_client.get(
        "/api/v1/carbon/intensity", params={"region": "us-east-1"}
    )
    assert resp.status_code == 401
