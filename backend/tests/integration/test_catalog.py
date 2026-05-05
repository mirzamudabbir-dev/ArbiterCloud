"""Integration tests for catalog API — requires running DB with seed data."""
import uuid

import httpx
import pytest

from app.db.session import get_session
from app.models.catalog import AIModel, Hardware

pytestmark = pytest.mark.integration


@pytest.fixture
async def auth_token(client: httpx.AsyncClient) -> str:
    email = f"catalog-test-{uuid.uuid4().hex[:8]}@example.com"
    resp = await client.post(
        "/api/v1/auth/register",
        json={
            "tenant_name": f"catalog-tenant-{uuid.uuid4().hex[:6]}",
            "email": email,
            "password": "pass123",
        },
    )
    assert resp.status_code == 201
    return str(resp.json()["access_token"])


async def test_list_models(client: httpx.AsyncClient, auth_token: str) -> None:
    resp = await client.get(
        "/api/v1/catalog/models",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) >= 5


async def test_list_hardware(client: httpx.AsyncClient, auth_token: str) -> None:
    resp = await client.get(
        "/api/v1/catalog/hardware",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 200, resp.text
    assert len(resp.json()) >= 4


async def test_list_profiles_filter_by_model(client: httpx.AsyncClient, auth_token: str) -> None:
    models_resp = await client.get(
        "/api/v1/catalog/models",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    llama = next(m for m in models_resp.json() if m["name"] == "llama-3-8b")
    llama_id = llama["id"]

    resp = await client.get(
        f"/api/v1/catalog/profiles?model_id={llama_id}",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert resp.status_code == 200, resp.text
    profiles = resp.json()
    assert len(profiles) >= 1
    assert all(p["model_id"] == llama_id for p in profiles)


async def test_similarity_llama_on_l4(auth_token: str) -> None:
    from app.services.similarity import find_nearest_profile

    async with get_session(tenant_id=None) as db:
        llama_result = await db.execute(
            __import__("sqlalchemy", fromlist=["select"])
            .select(AIModel)
            .where(AIModel.name == "llama-3-8b")
        )
        llama = llama_result.scalar_one()

        l4_result = await db.execute(
            __import__("sqlalchemy", fromlist=["select"])
            .select(Hardware)
            .where(Hardware.model == "L4")
        )
        l4 = l4_result.scalar_one()

        profile, penalty = await find_nearest_profile(llama.id, l4.id, db)

    assert profile is not None
    assert profile.model_id == llama.id
    assert penalty < 0.1


async def test_calibration_job_lifecycle(client: httpx.AsyncClient, auth_token: str) -> None:
    models_resp = await client.get(
        "/api/v1/catalog/models",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    hw_resp = await client.get(
        "/api/v1/catalog/hardware",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    model_id = models_resp.json()[0]["id"]
    hardware_id = hw_resp.json()[0]["id"]

    create_resp = await client.post(
        "/api/v1/catalog/calibration-jobs",
        json={"model_id": model_id, "hardware_id": hardware_id},
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert create_resp.status_code == 201, create_resp.text
    job = create_resp.json()
    assert job["status"] == "queued"
    job_id = job["id"]

    get_resp = await client.get(
        f"/api/v1/catalog/calibration-jobs/{job_id}",
        headers={"Authorization": f"Bearer {auth_token}"},
    )
    assert get_resp.status_code == 200, get_resp.text
    assert get_resp.json()["status"] == "queued"
    assert get_resp.json()["id"] == job_id
