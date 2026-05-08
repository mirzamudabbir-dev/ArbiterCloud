"""Unit tests for CarbonAwareOperator — all API calls are mocked."""
from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "sdk" / "python"))

FIXTURE_YAML = (
    Path(__file__).parent.parent.parent / "github-action" / "tests" / "fixtures" / "fixture-workload.yaml"
)


def _make_airflow_stubs() -> None:
    """Stub out airflow modules so tests run without a full Airflow install."""
    import types

    if "airflow" in sys.modules:
        return

    airflow = types.ModuleType("airflow")
    airflow_models = types.ModuleType("airflow.models")
    airflow_exceptions = types.ModuleType("airflow.exceptions")

    class BaseOperator:
        template_fields: tuple[str, ...] = ()

        def __init__(self, **kwargs: object) -> None:
            self.task_id = kwargs.get("task_id", "test_task")

        @property
        def log(self) -> MagicMock:
            return MagicMock()

    class AirflowException(Exception):
        pass

    class AirflowSkipException(AirflowException):
        pass

    airflow_models.BaseOperator = BaseOperator  # type: ignore[attr-defined]
    airflow_exceptions.AirflowException = AirflowException  # type: ignore[attr-defined]
    airflow_exceptions.AirflowSkipException = AirflowSkipException  # type: ignore[attr-defined]
    airflow.models = airflow_models  # type: ignore[attr-defined]
    airflow.exceptions = airflow_exceptions  # type: ignore[attr-defined]
    sys.modules["airflow"] = airflow
    sys.modules["airflow.models"] = airflow_models
    sys.modules["airflow.exceptions"] = airflow_exceptions


_make_airflow_stubs()

sys.path.insert(0, str(Path(__file__).parent.parent))

from airflow.exceptions import AirflowException, AirflowSkipException  # noqa: E402
from carbon_aware_operator import CarbonAwareOperator  # noqa: E402
from carbon_sdk.models import DataRequestResponse, RecommendationResponse, WorkloadResponse  # noqa: E402

_SUBMITTED = WorkloadResponse(
    id="wl-af-001",
    name="gpt2-eval-fixture",
    workload_class="eval_experiment",
    status="pending",
    tenant_id="t-001",
    created_at="2026-05-08T00:00:00Z",
    updated_at="2026-05-08T00:00:00Z",
)

_RECOMMENDATION_LOW = RecommendationResponse(
    type="recommendation",
    id="rec-af-001",
    rank=1,
    config={"hardware_id": "nvidia-a100-40gb", "region": "us-east-1"},
    predicted_co2e_kg=0.3,
    predicted_cost_usd=2.50,
    predicted_egress_cost_usd=0.05,
    confidence=0.85,
    explanation="Low-carbon A100 option.",
    naive_default_baseline={
        "hardware_id": "nvidia-v100",
        "region": "us-east-1",
        "estimated_co2e_kg": 0.9,
        "estimated_cost_usd": 5.0,
        "estimated_latency_ms": None,
    },
)

_RECOMMENDATION_HIGH = RecommendationResponse(
    type="recommendation",
    id="rec-af-002",
    rank=1,
    config={"hardware_id": "nvidia-v100", "region": "us-east-1"},
    predicted_co2e_kg=2.5,
    predicted_cost_usd=15.00,
    predicted_egress_cost_usd=0.10,
    confidence=0.75,
    explanation="High-carbon option.",
    naive_default_baseline={
        "hardware_id": "nvidia-v100",
        "region": "us-east-1",
        "estimated_co2e_kg": 2.5,
        "estimated_cost_usd": 15.0,
        "estimated_latency_ms": None,
    },
)

_DATA_REQUEST = DataRequestResponse(
    type="data_request",
    id="dr-af-001",
    reason="No profile for this model/hardware.",
    suggested_action="Run calibration job.",
    blocking_recommendation=True,
)


def _mock_client(recommendation: RecommendationResponse | DataRequestResponse) -> MagicMock:
    client = MagicMock()
    client.__enter__ = lambda s: s
    client.__exit__ = MagicMock(return_value=False)
    client.submit_workload.return_value = _SUBMITTED
    client.get_recommendation.return_value = recommendation
    return client


def _operator(**kwargs: object) -> CarbonAwareOperator:
    return CarbonAwareOperator(
        task_id="carbon_gate",
        workload_yaml_path=str(FIXTURE_YAML),
        carbon_threshold_kg=kwargs.pop("carbon_threshold_kg", 1.0),
        **kwargs,  # type: ignore[arg-type]
    )


@patch("carbon_aware_operator.CarbonClient")
def test_passes_under_threshold(mock_cls: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CARBONCTL_API_KEY", "test-key")
    mock_cls.return_value = _mock_client(_RECOMMENDATION_LOW)

    result = _operator(carbon_threshold_kg=1.0).execute({})

    assert result["gated"] is False
    assert result["predicted_co2e_kg"] == pytest.approx(0.3)


@patch("carbon_aware_operator.CarbonClient")
def test_fail_on_exceed_raises_airflow_exception(
    mock_cls: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CARBONCTL_API_KEY", "test-key")
    mock_cls.return_value = _mock_client(_RECOMMENDATION_HIGH)

    with pytest.raises(AirflowException, match="Carbon gate exceeded"):
        _operator(carbon_threshold_kg=1.0, on_exceed="fail").execute({})


@patch("carbon_aware_operator.CarbonClient")
def test_skip_on_exceed_raises_skip_exception(
    mock_cls: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CARBONCTL_API_KEY", "test-key")
    mock_cls.return_value = _mock_client(_RECOMMENDATION_HIGH)

    with pytest.raises(AirflowSkipException, match="Carbon gate exceeded"):
        _operator(carbon_threshold_kg=1.0, on_exceed="skip").execute({})


@patch("carbon_aware_operator.CarbonClient")
def test_warn_on_exceed_does_not_raise(
    mock_cls: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CARBONCTL_API_KEY", "test-key")
    mock_cls.return_value = _mock_client(_RECOMMENDATION_HIGH)

    result = _operator(carbon_threshold_kg=1.0, on_exceed="warn").execute({})

    assert result["gated"] is True
    assert result["predicted_co2e_kg"] == pytest.approx(2.5)


@patch("carbon_aware_operator.CarbonClient")
def test_data_request_always_passes(
    mock_cls: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CARBONCTL_API_KEY", "test-key")
    mock_cls.return_value = _mock_client(_DATA_REQUEST)

    result = _operator(carbon_threshold_kg=0.0).execute({})

    assert result["gated"] is False
    assert result["reason"] == "data_request"
