"""Airflow operator that consults the Carbon Optimization Platform before downstream tasks."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import Any, Literal

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "sdk" / "python"))

from airflow.exceptions import AirflowException, AirflowSkipException
from airflow.models import BaseOperator

from carbon_sdk import CarbonClient, CarbonSDKError
from carbon_sdk.models import DataRequestResponse, RecommendationResponse, WorkloadSubmit


class CarbonAwareOperator(BaseOperator):
    """Pre-flight operator that gates downstream tasks on optimizer carbon/cost predictions.

    Place this operator before any compute-heavy training or inference task.
    When the optimizer returns a DataRequest (insufficient data), the operator passes
    without gating — consistent with platform principle #2.

    :param workload_yaml_path: Path to the workload YAML file.
    :param carbon_threshold_kg: Maximum allowed predicted CO2e in kilograms.
    :param cost_threshold_usd: Optional maximum allowed predicted cost in USD.
    :param on_exceed: Action when threshold is exceeded — "fail" (default), "skip", or "warn".
    :param api_key_env: Name of the env var holding the API key.
    :param base_url_env: Name of the env var holding the API base URL.
    :param poll_interval_s: Seconds between recommendation polling attempts.
    :param poll_timeout_s: Total seconds before polling times out.
    """

    template_fields = ("workload_yaml_path",)

    def __init__(
        self,
        *,
        workload_yaml_path: str,
        carbon_threshold_kg: float,
        cost_threshold_usd: float | None = None,
        on_exceed: Literal["fail", "skip", "warn"] = "fail",
        api_key_env: str = "CARBONCTL_API_KEY",
        base_url_env: str = "CARBONCTL_BASE_URL",
        poll_interval_s: float = 5.0,
        poll_timeout_s: float = 120.0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.workload_yaml_path = workload_yaml_path
        self.carbon_threshold_kg = carbon_threshold_kg
        self.cost_threshold_usd = cost_threshold_usd
        self.on_exceed = on_exceed
        self.api_key_env = api_key_env
        self.base_url_env = base_url_env
        self.poll_interval_s = poll_interval_s
        self.poll_timeout_s = poll_timeout_s

    def execute(self, context: Any) -> dict[str, Any]:
        api_key = os.environ.get(self.api_key_env, "")
        if not api_key:
            raise AirflowException(
                f"Environment variable {self.api_key_env!r} is not set. "
                "Set it in your Airflow connection or environment."
            )
        base_url = os.environ.get(self.base_url_env, "http://localhost:8000")

        raw = yaml.safe_load(Path(self.workload_yaml_path).read_text())
        workload = WorkloadSubmit.model_validate(raw)

        with CarbonClient(api_key=api_key, base_url=base_url) as client:
            submitted = client.submit_workload(workload)
            self.log.info("Submitted workload %s (%s)", submitted.id, submitted.name)
            result = self._poll_recommendation(client, submitted.id)

        if isinstance(result, DataRequestResponse):
            self.log.warning(
                "Optimizer returned DataRequest for workload %s — reason: %s. "
                "Passing without carbon gate (insufficient data for recommendation).",
                submitted.id,
                result.reason,
            )
            return {"workload_id": submitted.id, "gated": False, "reason": "data_request"}

        self.log.info(
            "Recommendation received: %.3f kg CO2e, $%.2f, confidence %.2f",
            result.predicted_co2e_kg,
            result.predicted_cost_usd,
            result.confidence,
        )

        exceeded = self._threshold_exceeded(result)
        if not exceeded:
            self.log.info(
                "Carbon gate passed: %.3f kg CO2e ≤ %.3f kg threshold",
                result.predicted_co2e_kg,
                self.carbon_threshold_kg,
            )
            return {
                "workload_id": submitted.id,
                "gated": False,
                "predicted_co2e_kg": result.predicted_co2e_kg,
                "predicted_cost_usd": result.predicted_cost_usd,
            }

        msg = self._exceed_message(submitted.id, result)
        if self.on_exceed == "fail":
            raise AirflowException(msg)
        if self.on_exceed == "skip":
            raise AirflowSkipException(msg)
        self.log.warning(msg)
        return {
            "workload_id": submitted.id,
            "gated": True,
            "predicted_co2e_kg": result.predicted_co2e_kg,
            "predicted_cost_usd": result.predicted_cost_usd,
        }

    def _poll_recommendation(
        self,
        client: CarbonClient,
        workload_id: str,
    ) -> RecommendationResponse | DataRequestResponse:
        deadline = time.monotonic() + self.poll_timeout_s
        while True:
            try:
                return client.get_recommendation(workload_id)
            except CarbonSDKError as exc:
                if exc.status != 404 or time.monotonic() >= deadline:
                    raise
            self.log.info(
                "Recommendation for %s not ready, retrying in %.0fs…",
                workload_id,
                self.poll_interval_s,
            )
            time.sleep(self.poll_interval_s)

    def _threshold_exceeded(self, result: RecommendationResponse) -> bool:
        if result.predicted_co2e_kg > self.carbon_threshold_kg:
            return True
        if self.cost_threshold_usd is not None:
            return result.predicted_cost_usd > self.cost_threshold_usd
        return False

    def _exceed_message(self, workload_id: str, result: RecommendationResponse) -> str:
        parts = [
            f"Carbon gate exceeded for workload {workload_id!r}:",
            f"predicted {result.predicted_co2e_kg:.3f} kg CO2e > threshold {self.carbon_threshold_kg:.3f} kg",
        ]
        if self.cost_threshold_usd is not None and result.predicted_cost_usd > self.cost_threshold_usd:
            parts.append(
                f"predicted ${result.predicted_cost_usd:.2f} > cost threshold ${self.cost_threshold_usd:.2f}"
            )
        return "; ".join(parts)
