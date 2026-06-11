"""Observability tests: /metrics endpoint, 4 custom metrics, Sentry middleware (§6)."""
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient
from prometheus_client import REGISTRY

from app.core.metrics import (
    recommendations_generated_total,  # noqa: F401 — ensures metrics are registered
    recommendations_suppressed_total,  # noqa: F401
    solver_latency_seconds,  # noqa: F401
    validation_variance,  # noqa: F401
)
from app.main import app

# ── /metrics endpoint ──────────────────────────────────────────────────────────


@pytest.mark.asyncio
async def test_metrics_endpoint_returns_all_four_metrics() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/metrics")
    assert response.status_code == 200
    body = response.text
    assert "recommendations_generated_total" in body
    assert "recommendations_suppressed_total" in body
    assert "validation_variance" in body
    assert "solver_latency_seconds" in body


# ── recommendations_generated_total ───────────────────────────────────────────


@pytest.mark.asyncio
async def test_recommendations_generated_counter_increments() -> None:
    from app.services.optimizer.engine import run_optimization
    from app.services.optimizer.solvers.brute_force import CandidateSolution

    tenant_id = uuid.uuid4()
    workload_class = "training"

    workload = MagicMock()
    workload.id = uuid.uuid4()
    workload.tenant_id = tenant_id
    workload.workload_class = workload_class
    workload.allowed_regions = []
    workload.data_location = "us-east-1"
    workload.data_size_gb = 10.0
    workload.sla = {}
    workload.submitted_config = {"estimated_duration_hours": 1.0}

    tenant = MagicMock()
    tenant.confidence_threshold = 0.0
    tenant.settings = {}

    before = REGISTRY.get_sample_value(
        "recommendations_generated_total",
        {"tenant_id": str(tenant_id), "workload_class": workload_class},
    ) or 0.0

    best = CandidateSolution(
        hardware_id=uuid.uuid4(),
        hardware_model="NVIDIA A100",
        region_code="us-east-1",
        energy_kwh=1.0,
        co2e_kg=0.38,
        cost_usd=0.10,
        egress_cost_usd=0.0,
        latency_ms=3_600_000.0,
        confidence=0.9,
        locality_penalty=0.0,
        score=0.1,
    )

    with (
        patch(
            "app.services.optimizer.engine.brute_force_solve",
            new_callable=AsyncMock,
            return_value=[best],
        ),
        patch(
            "app.services.optimizer.engine.load_active_policies",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch(
            "app.services.optimizer.engine.check_suppression",
            return_value=MagicMock(should_suppress=False),
        ),
    ):
        db = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalar_one_or_none.return_value = None
        db.execute.return_value = mock_result
        await run_optimization(workload, tenant, db)

    after = REGISTRY.get_sample_value(
        "recommendations_generated_total",
        {"tenant_id": str(tenant_id), "workload_class": workload_class},
    ) or 0.0

    assert after == before + 1.0


# ── recommendations_suppressed_total ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_recommendations_suppressed_counter_increments_on_low_confidence() -> None:
    from app.services.optimizer.confidence import SuppressionResult
    from app.services.optimizer.engine import run_optimization

    tenant_id = uuid.uuid4()

    workload = MagicMock()
    workload.id = uuid.uuid4()
    workload.tenant_id = tenant_id
    workload.workload_class = "eval_experiment"
    workload.allowed_regions = []
    workload.data_location = "us-east-1"
    workload.data_size_gb = 1.0
    workload.sla = {}
    workload.submitted_config = {}

    tenant = MagicMock()
    tenant.confidence_threshold = 0.5
    tenant.settings = {}

    before = REGISTRY.get_sample_value(
        "recommendations_suppressed_total",
        {"tenant_id": str(tenant_id), "reason": "low_confidence"},
    ) or 0.0

    with (
        patch(
            "app.services.optimizer.engine.brute_force_solve",
            new_callable=AsyncMock,
            return_value=[MagicMock(confidence=0.3, score=0.0)],
        ),
        patch(
            "app.services.optimizer.engine.load_active_policies",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch(
            "app.services.optimizer.engine.check_suppression",
            return_value=SuppressionResult(
                should_suppress=True,
                reason="optimizer_confidence_too_low",
                suggested_action="provide_more_data",
            ),
        ),
    ):
        db = AsyncMock()
        await run_optimization(workload, tenant, db)

    after = REGISTRY.get_sample_value(
        "recommendations_suppressed_total",
        {"tenant_id": str(tenant_id), "reason": "low_confidence"},
    ) or 0.0

    assert after == before + 1.0


# ── validation_variance histogram ─────────────────────────────────────────────


@pytest.mark.asyncio
async def test_validation_variance_histogram_observed_for_all_metrics() -> None:
    from app.services.validation_service import record_validation

    tenant_id = uuid.uuid4()

    run = MagicMock()
    run.id = uuid.uuid4()
    run.tenant_id = tenant_id
    run.workload_id = uuid.uuid4()
    run.actual_co2e_kg = 0.5
    run.actual_cost_usd = 12.0
    run.actual_latency_ms = 3_800_000.0

    rec = MagicMock()
    rec.id = uuid.uuid4()
    rec.predicted_co2e_kg = 0.4
    rec.predicted_cost_usd = 10.0
    rec.predicted_latency_ms = 3_600_000.0

    def _count(metric_label: str) -> float:
        return REGISTRY.get_sample_value(
            "validation_variance_count",
            {"tenant_id": str(tenant_id), "metric": metric_label},
        ) or 0.0

    before = {m: _count(m) for m in ("co2e", "cost", "latency")}

    with patch(
        "app.services.validation_service.find_best_recommendation",
        new_callable=AsyncMock,
        return_value=rec,
    ):
        db = AsyncMock()
        result = await record_validation(run, db)

    assert result is not None
    for metric in ("co2e", "cost", "latency"):
        assert _count(metric) == before[metric] + 1.0, f"histogram not observed for {metric}"


# ── credential redaction (§IND-7) ─────────────────────────────────────────────


def test_redact_sensitive_keys_masks_credential_fields() -> None:
    from app.core.observability import _REDACTED_VALUE, _redact_sensitive_keys

    event_dict = {
        "event": "integration_connected",
        "credential": "super-secret-api-key",
        "encrypted_credential": "gAAAAA...",
        "api_key": "cpk_abcdef",
        "tenant_id": "tenant-1",
    }

    result = _redact_sensitive_keys(None, "info", dict(event_dict))

    assert result["credential"] == _REDACTED_VALUE
    assert result["encrypted_credential"] == _REDACTED_VALUE
    assert result["api_key"] == _REDACTED_VALUE
    assert result["tenant_id"] == "tenant-1"


# ── Sentry tenant context middleware ──────────────────────────────────────────


@pytest.mark.asyncio
async def test_sentry_tenant_middleware_sets_tag() -> None:
    """Verify SentryTenantMiddleware injects tenant_id into the Sentry scope."""
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import PlainTextResponse
    from starlette.routing import Route
    from starlette.testclient import TestClient

    from app.middleware.sentry import SentryTenantMiddleware

    tenant_id = str(uuid.uuid4())

    async def homepage(request: Request) -> PlainTextResponse:
        request.state.tenant_id = tenant_id
        return PlainTextResponse("ok")

    starlette_app = Starlette(routes=[Route("/", homepage)])
    starlette_app.add_middleware(SentryTenantMiddleware)

    with patch("app.middleware.sentry.sentry_sdk.configure_scope") as mock_scope:
        scope_ctx = MagicMock()
        mock_scope.return_value.__enter__ = MagicMock(return_value=scope_ctx)
        mock_scope.return_value.__exit__ = MagicMock(return_value=False)

        client = TestClient(starlette_app, raise_server_exceptions=False)
        client.get("/")

    scope_ctx.set_tag.assert_called_with("tenant_id", tenant_id)
