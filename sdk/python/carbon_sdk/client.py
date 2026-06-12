from __future__ import annotations

from typing import Any

import httpx
from pydantic import TypeAdapter

from carbon_sdk.models import (
    CancelSubscriptionResponse,
    CarbonSDKError,
    CatalogHardware,
    CatalogModel,
    CheckoutSessionResponse,
    DataRequestResponse,
    ExternalAccountLinkRead,
    OptimizerResult,
    RecommendationResponse,
    RunReport,
    ShadowSavingsReport,
    SubscriptionRead,
    WorkloadResponse,
    WorkloadSubmit,
)

_optimizer_result_adapter: TypeAdapter[RecommendationResponse | DataRequestResponse] = TypeAdapter(
    RecommendationResponse | DataRequestResponse
)


class CarbonClient:
    def __init__(self, api_key: str, base_url: str = "http://localhost:8000") -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=f"{self._base_url}/api/v1",
            headers={"X-API-Key": api_key},
            timeout=30.0,
        )

    def _raise_for_error(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        try:
            body = response.json()
            raise CarbonSDKError(
                status=response.status_code,
                title=body.get("title", response.reason_phrase),
                detail=body.get("detail", ""),
                code=body.get("code", ""),
            )
        except (ValueError, KeyError):
            raise CarbonSDKError(
                status=response.status_code,
                title=response.reason_phrase,
                detail=response.text,
            )

    def submit_workload(self, workload: WorkloadSubmit) -> WorkloadResponse:
        resp = self._client.post("/workloads", json=workload.model_dump(mode="json", exclude_none=True))
        self._raise_for_error(resp)
        return WorkloadResponse.model_validate(resp.json())

    def get_workload(self, workload_id: str) -> WorkloadResponse:
        resp = self._client.get(f"/workloads/{workload_id}")
        self._raise_for_error(resp)
        return WorkloadResponse.model_validate(resp.json())

    def get_recommendation(self, workload_id: str) -> OptimizerResult:
        resp = self._client.get(f"/workloads/{workload_id}/recommendation")
        self._raise_for_error(resp)
        return _optimizer_result_adapter.validate_python(resp.json())

    def report_run(self, workload_id: str, run: RunReport) -> dict[str, Any]:
        resp = self._client.post(
            f"/workloads/{workload_id}/runs",
            json=run.model_dump(mode="json", exclude_none=True),
        )
        self._raise_for_error(resp)
        return resp.json()  # type: ignore[no-any-return]

    def shadow_savings_report(self) -> ShadowSavingsReport:
        resp = self._client.get("/reports/shadow-savings")
        self._raise_for_error(resp)
        return ShadowSavingsReport.model_validate(resp.json())

    def list_models(self) -> list[CatalogModel]:
        resp = self._client.get("/catalog/models")
        self._raise_for_error(resp)
        return [CatalogModel.model_validate(m) for m in resp.json()]

    def list_hardware(self) -> list[CatalogHardware]:
        resp = self._client.get("/catalog/hardware")
        self._raise_for_error(resp)
        return [CatalogHardware.model_validate(h) for h in resp.json()]

    def connect_runpod(self, api_key: str) -> ExternalAccountLinkRead:
        resp = self._client.post("/integrations/runpod/connect", json={"api_key": api_key})
        self._raise_for_error(resp)
        return ExternalAccountLinkRead.model_validate(resp.json())

    def get_runpod_link(self) -> ExternalAccountLinkRead:
        resp = self._client.get("/integrations/runpod")
        self._raise_for_error(resp)
        return ExternalAccountLinkRead.model_validate(resp.json())

    def sync_runpod(self) -> None:
        resp = self._client.post("/integrations/runpod/sync")
        self._raise_for_error(resp)

    def revoke_runpod(self) -> None:
        resp = self._client.delete("/integrations/runpod")
        self._raise_for_error(resp)

    def get_subscription(self) -> SubscriptionRead:
        resp = self._client.get("/billing/subscription")
        self._raise_for_error(resp)
        return SubscriptionRead.model_validate(resp.json())

    def create_checkout_session(self) -> CheckoutSessionResponse:
        resp = self._client.post("/billing/checkout-session")
        self._raise_for_error(resp)
        return CheckoutSessionResponse.model_validate(resp.json())

    def cancel_subscription(self) -> CancelSubscriptionResponse:
        resp = self._client.post("/billing/cancel-subscription")
        self._raise_for_error(resp)
        return CancelSubscriptionResponse.model_validate(resp.json())

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "CarbonClient":
        return self

    def __exit__(self, *_: Any) -> None:
        self.close()
