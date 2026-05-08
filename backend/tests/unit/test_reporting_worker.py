"""Unit tests for reporting_worker — BUG-06 (CSV variance), BUG-07 (PDF accuracy), BUG-08 (JSON)."""
import json
import uuid
from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest

from app.workers.reporting_worker import _build_csv, _build_json, _build_pdf


def _make_rec(
    workload_id: uuid.UUID | None = None,
    rec_id: uuid.UUID | None = None,
    baseline_cost: float = 100.0,
    baseline_co2e: float = 1.0,
) -> MagicMock:
    rec = MagicMock()
    rec.id = rec_id or uuid.uuid4()
    rec.workload_id = workload_id or uuid.uuid4()
    rec.predicted_cost_usd = 70.0
    rec.predicted_co2e_kg = 0.7
    rec.confidence = 0.85
    rec.naive_default_baseline = {
        "baseline_cost_usd": baseline_cost,
        "baseline_co2e_kg": baseline_co2e,
    }
    rec.generated_at = datetime.now(UTC)
    return rec


def _make_vr(
    rec_id: uuid.UUID,
    co2e: float = 0.10,
    cost: float = 0.15,
    latency: float = 0.05,
    recorded_at: datetime | None = None,
) -> MagicMock:
    vr = MagicMock()
    vr.recommendation_id = rec_id
    vr.variance_co2e = co2e
    vr.variance_cost = cost
    vr.variance_latency = latency
    vr.recorded_at = recorded_at or datetime.now(UTC)
    return vr


# ---------------------------------------------------------------------------
# BUG-06: CSV variance columns
# ---------------------------------------------------------------------------

def test_csv_header_includes_variance_columns() -> None:
    rec = _make_rec()
    result = _build_csv([(rec, "training")], [])
    headers = result.decode("utf-8").splitlines()[0].split(",")
    assert "variance_co2e_pct" in headers
    assert "variance_cost_pct" in headers
    assert "variance_latency_pct" in headers


def test_csv_variance_columns_populated_when_validation_record_exists() -> None:
    rec_id = uuid.uuid4()
    rec = _make_rec(rec_id=rec_id)
    vr = _make_vr(rec_id, co2e=0.10, cost=0.20, latency=0.05)

    result = _build_csv([(rec, "training")], [vr])
    lines = result.decode("utf-8").strip().splitlines()
    header_idx = {h: i for i, h in enumerate(lines[0].split(","))}
    row = lines[1].split(",")

    assert row[header_idx["variance_co2e_pct"]] == "10.00"
    assert row[header_idx["variance_cost_pct"]] == "20.00"
    assert row[header_idx["variance_latency_pct"]] == "5.00"


def test_csv_variance_columns_empty_when_no_validation_record() -> None:
    rec = _make_rec()
    result = _build_csv([(rec, "training")], [])
    lines = result.decode("utf-8").strip().splitlines()
    header_idx = {h: i for i, h in enumerate(lines[0].split(","))}
    row = lines[1].split(",")

    assert row[header_idx["variance_co2e_pct"]] == ""
    assert row[header_idx["variance_cost_pct"]] == ""
    assert row[header_idx["variance_latency_pct"]] == ""


# ---------------------------------------------------------------------------
# BUG-07: PDF Prediction Accuracy section
# ---------------------------------------------------------------------------

def test_pdf_contains_prediction_accuracy_section() -> None:
    tenant = MagicMock()
    tenant.name = "Test Tenant"

    from_dt = datetime(2026, 1, 1, tzinfo=UTC)
    to_dt = datetime(2026, 2, 1, tzinfo=UTC)

    rec_id = uuid.uuid4()
    rec = _make_rec(rec_id=rec_id)
    vr = _make_vr(rec_id, recorded_at=datetime(2026, 1, 28, tzinfo=UTC))

    pdf_bytes = _build_pdf(tenant, from_dt, to_dt, [(rec, "training")], [vr], [])
    assert b"Prediction Accuracy" in pdf_bytes


def test_pdf_contains_variance_goal_text() -> None:
    tenant = MagicMock()
    tenant.name = "Test Tenant"

    from_dt = datetime(2026, 1, 1, tzinfo=UTC)
    to_dt = datetime(2026, 2, 1, tzinfo=UTC)

    pdf_bytes = _build_pdf(tenant, from_dt, to_dt, [], [], [])
    assert b"15%" in pdf_bytes


# ---------------------------------------------------------------------------
# BUG-08: JSON export
# ---------------------------------------------------------------------------

def test_json_is_valid_json() -> None:
    rec_id = uuid.uuid4()
    rec = _make_rec(rec_id=rec_id)
    vr = _make_vr(rec_id)
    from_dt = datetime(2026, 1, 1, tzinfo=UTC)
    to_dt = datetime(2026, 2, 1, tzinfo=UTC)

    result = _build_json(from_dt, to_dt, [(rec, "training")], [vr], [])
    data = json.loads(result.decode("utf-8"))
    assert isinstance(data, dict)


def test_json_contains_validation_records_key() -> None:
    rec_id = uuid.uuid4()
    rec = _make_rec(rec_id=rec_id)
    vr = _make_vr(rec_id, co2e=0.12, cost=0.18, latency=0.03)
    from_dt = datetime(2026, 1, 1, tzinfo=UTC)
    to_dt = datetime(2026, 2, 1, tzinfo=UTC)

    data = json.loads(_build_json(from_dt, to_dt, [(rec, "training")], [vr], []))
    assert "validation_records" in data
    assert len(data["validation_records"]) == 1
    assert data["validation_records"][0]["variance_co2e"] == pytest.approx(0.12)


def test_json_contains_recommendations_and_summary() -> None:
    from_dt = datetime(2026, 1, 1, tzinfo=UTC)
    to_dt = datetime(2026, 2, 1, tzinfo=UTC)
    rec = _make_rec(baseline_cost=100.0, baseline_co2e=1.0)

    data = json.loads(_build_json(from_dt, to_dt, [(rec, "eval_experiment")], [], []))
    assert "summary" in data
    assert "recommendations" in data
    assert data["summary"]["total_cost_savings_usd"] == pytest.approx(30.0)
    assert data["summary"]["total_carbon_savings_kg"] == pytest.approx(0.3)
