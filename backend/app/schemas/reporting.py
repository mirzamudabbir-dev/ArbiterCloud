import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class ShadowSavingsByClass(BaseModel):
    workload_class: str
    cost_savings_usd: float
    carbon_savings_kg: float
    recommendation_count: int


class ReportSummary(BaseModel):
    period_from: datetime
    period_to: datetime
    total_workloads: int
    recommendations_issued: int
    data_requests_issued: int
    total_cost_savings_usd: float
    total_carbon_savings_kg: float
    avg_variance_cost: float | None
    avg_variance_carbon: float | None
    sla_compliance_pct: float | None


class ShadowSavingsReport(BaseModel):
    shadow_period_from: datetime
    shadow_period_to: datetime | None
    total_cost_savings_usd: float
    total_carbon_savings_kg: float
    by_class: list[ShadowSavingsByClass]


class ReportExportCreate(BaseModel):
    format: Literal["json", "csv", "pdf"] = "csv"
    period_from: datetime | None = None
    period_to: datetime | None = None


class ReportExportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: str
    format: str
    period_from: datetime | None
    period_to: datetime | None
    download_url: str | None
    created_at: datetime
