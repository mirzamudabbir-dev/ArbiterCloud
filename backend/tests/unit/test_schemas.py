"""Unit tests for Pydantic schemas — no database required."""
import uuid
from datetime import UTC, datetime

import pytest

from app.core.enums import (
    AccountType,
    OperationalMode,
    ProfileSource,
    TenantPlan,
    WorkloadClass,
    WorkloadStatus,
)
from app.schemas.tenant import TenantCreate, TenantRead, TenantUpdate
from app.schemas.workload import WorkloadCreate, WorkloadProfileRead, WorkloadRead


class TestTenantCreate:
    def test_defaults(self) -> None:
        t = TenantCreate(name="acme")
        assert t.plan == TenantPlan.FREE
        assert t.operational_mode == OperationalMode.SHADOW
        assert t.confidence_threshold == 0.5
        assert t.settings == {}

    def test_custom_values(self) -> None:
        t = TenantCreate(
            name="big-co",
            plan=TenantPlan.ENTERPRISE,
            operational_mode=OperationalMode.ADVISORY,
            confidence_threshold=0.8,
            settings={"key": "value"},
        )
        assert t.plan == TenantPlan.ENTERPRISE
        assert t.confidence_threshold == 0.8


class TestTenantUpdate:
    def test_all_optional(self) -> None:
        u = TenantUpdate()
        assert u.name is None
        assert u.plan is None
        assert u.confidence_threshold is None
        assert u.settings is None

    def test_partial_update(self) -> None:
        u = TenantUpdate(name="new-name")
        assert u.name == "new-name"
        assert u.plan is None


class TestTenantRead:
    def test_from_orm_dict(self) -> None:
        now = datetime.now(tz=UTC)
        tid = uuid.uuid4()
        data = {
            "id": tid,
            "name": "acme",
            "account_type": AccountType.ORGANIZATION,
            "plan": TenantPlan.FREE,
            "operational_mode": OperationalMode.SHADOW,
            "confidence_threshold": 0.5,
            "settings": {},
            "created_at": now,
            "updated_at": now,
        }
        read = TenantRead.model_validate(data)
        assert read.id == tid
        assert read.account_type == AccountType.ORGANIZATION
        assert read.plan == TenantPlan.FREE
        assert read.operational_mode == OperationalMode.SHADOW


class TestWorkloadCreate:
    def test_required_fields(self) -> None:
        model_id = uuid.uuid4()
        w = WorkloadCreate(
            name="my-job",
            workload_class=WorkloadClass.TRAINING,
            model_id=model_id,
            framework="pytorch",
            submitted_config={"batch_size": 64},
            sla={"max_latency_ms": 5000},
            data_location="s3://bucket/data",
            data_size_gb=10.0,
        )
        assert w.name == "my-job"
        assert w.allowed_regions == []
        assert w.meta == {}

    def test_invalid_workload_class_rejected(self) -> None:
        with pytest.raises(Exception):
            WorkloadCreate(
                name="job",
                workload_class="invalid_class",  # type: ignore[arg-type]
                model_id=uuid.uuid4(),
                framework="pytorch",
                submitted_config={},
                sla={},
                data_location="s3://x",
                data_size_gb=1.0,
            )


class TestWorkloadRead:
    def test_from_orm_dict(self) -> None:
        now = datetime.now(tz=UTC)
        tid = uuid.uuid4()
        mid = uuid.uuid4()
        wid = uuid.uuid4()
        data = {
            "id": wid,
            "tenant_id": tid,
            "name": "job",
            "workload_class": WorkloadClass.TRAINING,
            "model_id": mid,
            "framework": "pytorch",
            "status": WorkloadStatus.PENDING,
            "submitted_config": {},
            "sla": {},
            "data_location": "s3://x",
            "data_size_gb": 1.0,
            "allowed_regions": [],
            "meta": {},
            "created_at": now,
            "updated_at": now,
        }
        read = WorkloadRead.model_validate(data)
        assert read.id == wid
        assert read.tenant_id == tid
        assert read.status == WorkloadStatus.PENDING


class TestWorkloadProfileRead:
    def test_nullable_neighbor(self) -> None:
        now = datetime.now(tz=UTC)
        data = {
            "id": uuid.uuid4(),
            "tenant_id": uuid.uuid4(),
            "workload_id": uuid.uuid4(),
            "estimated_energy_kwh": 1.5,
            "estimated_co2e_kg": 0.6,
            "estimated_cost_usd": 2.4,
            "estimated_egress_cost_usd": 0.1,
            "confidence": 0.9,
            "source": ProfileSource.TELEMETRY,
            "similarity_neighbor_id": None,
            "created_at": now,
            "updated_at": now,
        }
        read = WorkloadProfileRead.model_validate(data)
        assert read.similarity_neighbor_id is None
        assert read.confidence == 0.9

    def test_with_neighbor(self) -> None:
        now = datetime.now(tz=UTC)
        neighbor = uuid.uuid4()
        data = {
            "id": uuid.uuid4(),
            "tenant_id": uuid.uuid4(),
            "workload_id": uuid.uuid4(),
            "estimated_energy_kwh": 1.5,
            "estimated_co2e_kg": 0.6,
            "estimated_cost_usd": 2.4,
            "estimated_egress_cost_usd": 0.1,
            "confidence": 0.7,
            "source": ProfileSource.SIMILARITY_ESTIMATE,
            "similarity_neighbor_id": neighbor,
            "created_at": now,
            "updated_at": now,
        }
        read = WorkloadProfileRead.model_validate(data)
        assert read.similarity_neighbor_id == neighbor
