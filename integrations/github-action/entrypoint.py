"""GitHub Action entrypoint: submit a workload and fail if predicted carbon exceeds threshold."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from typing import NamedTuple

import yaml

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "sdk" / "python"))

from carbon_sdk import CarbonClient, CarbonSDKError
from carbon_sdk.models import (
    DataRequestResponse,
    RecommendationResponse,
    WorkloadSubmit,
)

_POLL_INTERVAL_S = 3.0
_POLL_TIMEOUT_S = 90.0


class GateResult(NamedTuple):
    passed: bool
    message: str
    predicted_gco2e: float | None


def _poll_recommendation(
    client: CarbonClient,
    workload_id: str,
) -> RecommendationResponse | DataRequestResponse:
    deadline = time.monotonic() + _POLL_TIMEOUT_S
    while True:
        try:
            return client.get_recommendation(workload_id)
        except CarbonSDKError as exc:
            if exc.status != 404 or time.monotonic() >= deadline:
                raise
        time.sleep(_POLL_INTERVAL_S)


def run_carbon_gate(
    workload_file: str,
    threshold_gco2e: float,
    api_key: str,
    base_url: str,
) -> GateResult:
    raw = yaml.safe_load(Path(workload_file).read_text())
    workload = WorkloadSubmit.model_validate(raw)

    with CarbonClient(api_key=api_key, base_url=base_url) as client:
        submitted = client.submit_workload(workload)
        print(f"Submitted workload {submitted.id} ({submitted.name})")

        result = _poll_recommendation(client, submitted.id)

    if isinstance(result, DataRequestResponse):
        msg = (
            f"Optimizer returned DataRequest for workload {submitted.id!r} — "
            f"reason: {result.reason}. Passing without carbon gate (insufficient data)."
        )
        return GateResult(passed=True, message=msg, predicted_gco2e=None)

    predicted_gco2e = result.predicted_co2e_kg * 1000
    if predicted_gco2e > threshold_gco2e:
        msg = (
            f"Carbon threshold exceeded: {predicted_gco2e:.1f} gCO2e "
            f"> threshold {threshold_gco2e:.1f} gCO2e "
            f"(workload {submitted.id!r}, confidence {result.confidence:.2f})"
        )
        return GateResult(passed=False, message=msg, predicted_gco2e=predicted_gco2e)

    msg = (
        f"Carbon check passed: {predicted_gco2e:.1f} gCO2e "
        f"≤ threshold {threshold_gco2e:.1f} gCO2e "
        f"(workload {submitted.id!r}, confidence {result.confidence:.2f})"
    )
    return GateResult(passed=True, message=msg, predicted_gco2e=predicted_gco2e)


def _write_github_output(key: str, value: str) -> None:
    github_output = os.environ.get("GITHUB_OUTPUT", "")
    if github_output:
        with open(github_output, "a") as f:
            f.write(f"{key}={value}\n")


def main() -> None:
    workload_file = os.environ.get("INPUT_WORKLOAD_FILE", "")
    threshold_raw = os.environ.get("INPUT_CARBON_THRESHOLD_GCO2E", "")
    api_key = os.environ.get("INPUT_API_KEY", "")
    base_url = os.environ.get("INPUT_BASE_URL", "http://localhost:8000")

    if not workload_file:
        print("::error::INPUT_WORKLOAD_FILE is required")
        sys.exit(1)
    if not threshold_raw:
        print("::error::INPUT_CARBON_THRESHOLD_GCO2E is required")
        sys.exit(1)
    if not api_key:
        print("::error::INPUT_API_KEY is required")
        sys.exit(1)

    try:
        threshold_gco2e = float(threshold_raw)
    except ValueError:
        print(f"::error::Invalid carbon_threshold_gco2e: {threshold_raw!r}")
        sys.exit(1)

    try:
        gate = run_carbon_gate(workload_file, threshold_gco2e, api_key, base_url)
    except CarbonSDKError as exc:
        print(f"::error::API error: {exc}")
        sys.exit(1)
    except FileNotFoundError as exc:
        print(f"::error::Workload file not found: {exc}")
        sys.exit(1)
    except Exception as exc:  # noqa: BLE001
        print(f"::error::Unexpected error: {exc}")
        sys.exit(1)

    if gate.predicted_gco2e is not None:
        _write_github_output("predicted_gco2e", f"{gate.predicted_gco2e:.1f}")
    _write_github_output("check_passed", str(gate.passed).lower())

    if gate.passed:
        print(f"::notice::{gate.message}")
    else:
        print(f"::error::{gate.message}")
        sys.exit(1)


if __name__ == "__main__":
    main()
