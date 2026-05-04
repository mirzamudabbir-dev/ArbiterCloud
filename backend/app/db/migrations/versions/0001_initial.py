"""Initial schema — all tables, indexes, and TimescaleDB hypertables.

Revision ID: 0001
Revises:
Create Date: 2026-05-04 00:00:00.000000

"""
from collections.abc import Sequence

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    # ── tenants ────────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE tenants (
            id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            name                 VARCHAR(255) NOT NULL,
            plan                 VARCHAR(20)  NOT NULL DEFAULT 'free',
            operational_mode     VARCHAR(20)  NOT NULL DEFAULT 'shadow',
            confidence_threshold FLOAT        NOT NULL DEFAULT 0.5,
            settings             JSONB        NOT NULL DEFAULT '{}',
            created_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at           TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)

    # ── models ─────────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE models (
            id                UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            name              VARCHAR(255) NOT NULL UNIQUE,
            family            VARCHAR(100) NOT NULL,
            architecture      VARCHAR(50)  NOT NULL,
            parameter_count   INTEGER      NOT NULL,
            framework         VARCHAR(100) NOT NULL,
            default_precision VARCHAR(10)  NOT NULL,
            created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)

    # ── hardware ───────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE hardware (
            id                    UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            vendor                VARCHAR(100) NOT NULL,
            model                 VARCHAR(100) NOT NULL,
            tdp_watts             INTEGER      NOT NULL,
            flops_fp16            FLOAT        NOT NULL,
            flops_int8            FLOAT        NOT NULL,
            memory_gb             INTEGER      NOT NULL,
            memory_bandwidth_gbps FLOAT        NOT NULL,
            flops_class           VARCHAR(50)  NOT NULL,
            created_at            TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at            TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)

    # ── regions ────────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE regions (
            id                UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            code              VARCHAR(50)  NOT NULL UNIQUE,
            name              VARCHAR(255) NOT NULL,
            country           VARCHAR(100) NOT NULL,
            grid_zone         VARCHAR(100) NOT NULL,
            latitude          FLOAT        NOT NULL,
            longitude         FLOAT        NOT NULL,
            egress_cost_per_gb JSONB       NOT NULL DEFAULT '{}',
            created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)

    # ── users ──────────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE users (
            id            UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id     UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            email         VARCHAR(255) NOT NULL UNIQUE,
            role          VARCHAR(20)  NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_users_tenant_id ON users (tenant_id)")

    # ── api_keys ───────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE api_keys (
            id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id   UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            key_hash    VARCHAR(255) NOT NULL UNIQUE,
            name        VARCHAR(255) NOT NULL,
            last_used_at TIMESTAMPTZ NULL,
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_api_keys_tenant_id ON api_keys (tenant_id)")

    # ── workloads ──────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE workloads (
            id               UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id        UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            name             VARCHAR(255) NOT NULL,
            workload_class   VARCHAR(50)  NOT NULL,
            model_id         UUID        NOT NULL REFERENCES models(id),
            framework        VARCHAR(100) NOT NULL,
            status           VARCHAR(30)  NOT NULL DEFAULT 'pending',
            submitted_config JSONB        NOT NULL,
            sla              JSONB        NOT NULL,
            data_location    VARCHAR(100) NOT NULL,
            data_size_gb     FLOAT        NOT NULL,
            allowed_regions  TEXT[]       NOT NULL DEFAULT '{}',
            metadata         JSONB        NOT NULL DEFAULT '{}',
            created_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at       TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_workloads_tenant_id ON workloads (tenant_id)")
    op.execute("CREATE INDEX ix_workloads_model_id ON workloads (model_id)")

    # ── workload_profiles ──────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE workload_profiles (
            id                      UUID       PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id               UUID       NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            workload_id             UUID       NOT NULL REFERENCES workloads(id),
            estimated_energy_kwh    FLOAT      NOT NULL,
            estimated_co2e_kg       FLOAT      NOT NULL,
            estimated_cost_usd      FLOAT      NOT NULL,
            estimated_egress_cost_usd FLOAT    NOT NULL,
            confidence              FLOAT      NOT NULL,
            source                  VARCHAR(30) NOT NULL DEFAULT 'fallback',
            similarity_neighbor_id  UUID       NULL,
            created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at              TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_workload_profiles_tenant_id ON workload_profiles (tenant_id)")
    op.execute("CREATE INDEX ix_workload_profiles_workload_id ON workload_profiles (workload_id)")

    # ── workload_runs (hypertable on started_at) ───────────────────────────
    op.execute("""
        CREATE TABLE workload_runs (
            id                   UUID        NOT NULL DEFAULT gen_random_uuid(),
            tenant_id            UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            workload_id          UUID        NOT NULL REFERENCES workloads(id),
            started_at           TIMESTAMPTZ NOT NULL,
            finished_at          TIMESTAMPTZ NULL,
            actual_energy_kwh    FLOAT       NULL,
            actual_co2e_kg       FLOAT       NULL,
            actual_cost_usd      FLOAT       NULL,
            actual_egress_cost_usd FLOAT     NULL,
            actual_latency_ms    FLOAT       NULL,
            hardware_used        VARCHAR(100) NOT NULL,
            region               VARCHAR(50)  NOT NULL,
            PRIMARY KEY (id, started_at)
        )
    """)
    op.execute("CREATE INDEX ix_workload_runs_tenant_id ON workload_runs (tenant_id)")
    op.execute("CREATE INDEX ix_workload_runs_workload_id ON workload_runs (workload_id)")

    # ── efficiency_profiles ────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE efficiency_profiles (
            id                UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            model_id          UUID        NOT NULL,
            hardware_id       UUID        NOT NULL,
            precision         VARCHAR(10)  NOT NULL,
            throughput_per_sec FLOAT       NOT NULL,
            avg_utilization   FLOAT        NOT NULL,
            flops_per_watt    FLOAT        NOT NULL,
            confidence_floor  FLOAT        NOT NULL,
            source            VARCHAR(30)  NOT NULL,
            source_url        VARCHAR(512) NULL,
            measured_at       TIMESTAMPTZ  NOT NULL,
            last_validated_at TIMESTAMPTZ  NOT NULL,
            created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    op.execute(
        "CREATE INDEX ix_efficiency_profiles_model_id ON efficiency_profiles (model_id)"
    )
    op.execute(
        "CREATE INDEX ix_efficiency_profiles_hardware_id"
        " ON efficiency_profiles (hardware_id)"
    )

    # ── calibration_jobs ───────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE calibration_jobs (
            id                        UUID       PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id                 UUID       NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            model_id                  UUID       NOT NULL REFERENCES models(id),
            hardware_id               UUID       NOT NULL REFERENCES hardware(id),
            status                    VARCHAR(20) NOT NULL DEFAULT 'queued',
            result_profile_id         UUID       NULL REFERENCES efficiency_profiles(id),
            requested_by_workload_id  UUID       NULL REFERENCES workloads(id),
            created_at                TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at                TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_calibration_jobs_tenant_id ON calibration_jobs (tenant_id)")
    op.execute("CREATE INDEX ix_calibration_jobs_model_id ON calibration_jobs (model_id)")
    op.execute("CREATE INDEX ix_calibration_jobs_hardware_id ON calibration_jobs (hardware_id)")

    # ── recommendations ────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE recommendations (
            id                         UUID    PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id                  UUID    NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            workload_id                UUID        NOT NULL REFERENCES workloads(id),
            rank                       INTEGER     NOT NULL,
            config                     JSONB       NOT NULL,
            predicted_co2e_kg          FLOAT       NOT NULL,
            predicted_cost_usd         FLOAT       NOT NULL,
            predicted_egress_cost_usd  FLOAT       NOT NULL,
            predicted_latency_ms       FLOAT       NOT NULL,
            confidence                 FLOAT       NOT NULL,
            explanation                TEXT        NOT NULL,
            naive_default_baseline     JSONB       NOT NULL,
            counterfactual_alternatives JSONB      NOT NULL DEFAULT '{}',
            generated_at               TIMESTAMPTZ NOT NULL,
            created_at                 TIMESTAMPTZ NOT NULL DEFAULT now(),
            updated_at                 TIMESTAMPTZ NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_recommendations_tenant_id ON recommendations (tenant_id)")
    op.execute("CREATE INDEX ix_recommendations_workload_id ON recommendations (workload_id)")

    # ── data_requests ──────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE data_requests (
            id                      UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id               UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            workload_id             UUID        NOT NULL REFERENCES workloads(id),
            reason                  VARCHAR(100) NOT NULL,
            suggested_action        VARCHAR(100) NOT NULL,
            blocking_recommendation BOOLEAN     NOT NULL,
            created_at              TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at              TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_data_requests_tenant_id ON data_requests (tenant_id)")
    op.execute("CREATE INDEX ix_data_requests_workload_id ON data_requests (workload_id)")

    # ── carbon_intensity_samples (hypertable on timestamp) ─────────────────
    op.execute("""
        CREATE TABLE carbon_intensity_samples (
            id          UUID        NOT NULL DEFAULT gen_random_uuid(),
            region_id   UUID        NOT NULL,
            timestamp   TIMESTAMPTZ NOT NULL,
            gco2_per_kwh FLOAT      NOT NULL,
            type        VARCHAR(20)  NOT NULL,
            source      VARCHAR(50)  NOT NULL,
            PRIMARY KEY (id, timestamp)
        )
    """)
    op.execute(
        "CREATE INDEX ix_carbon_intensity_samples_region_id"
        " ON carbon_intensity_samples (region_id)"
    )

    # ── validation_records (hypertable on recorded_at) ─────────────────────
    op.execute("""
        CREATE TABLE validation_records (
            id                UUID        NOT NULL DEFAULT gen_random_uuid(),
            tenant_id         UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            workload_run_id   UUID        NOT NULL,
            recommendation_id UUID        NOT NULL REFERENCES recommendations(id),
            variance_co2e     FLOAT       NOT NULL,
            variance_cost     FLOAT       NOT NULL,
            variance_latency  FLOAT       NOT NULL,
            recorded_at       TIMESTAMPTZ NOT NULL,
            PRIMARY KEY (id, recorded_at)
        )
    """)
    op.execute(
        "CREATE INDEX ix_validation_records_tenant_id ON validation_records (tenant_id)"
    )
    op.execute(
        "CREATE INDEX ix_validation_records_workload_run_id"
        " ON validation_records (workload_run_id)"
    )
    op.execute(
        "CREATE INDEX ix_validation_records_recommendation_id"
        " ON validation_records (recommendation_id)"
    )

    # ── policies ───────────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE policies (
            id                   UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id            UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            name                 VARCHAR(255) NOT NULL,
            enabled              BOOLEAN     NOT NULL DEFAULT TRUE,
            rules                JSONB       NOT NULL,
            enforcement_mode     VARCHAR(20)  NOT NULL DEFAULT 'shadow',
            workload_class_scope TEXT[]      NULL,
            created_at           TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at           TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_policies_tenant_id ON policies (tenant_id)")

    # ── policy_evaluations ─────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE policy_evaluations (
            id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id   UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            workload_id UUID        NOT NULL REFERENCES workloads(id),
            policy_id   UUID        NOT NULL REFERENCES policies(id),
            result      VARCHAR(20)  NOT NULL,
            details     JSONB        NOT NULL,
            evaluated_at TIMESTAMPTZ NOT NULL,
            created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
            updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_policy_evaluations_tenant_id ON policy_evaluations (tenant_id)")
    op.execute("CREATE INDEX ix_policy_evaluations_workload_id ON policy_evaluations (workload_id)")
    op.execute("CREATE INDEX ix_policy_evaluations_policy_id ON policy_evaluations (policy_id)")

    # ── mode_changes ───────────────────────────────────────────────────────
    op.execute("""
        CREATE TABLE mode_changes (
            id           UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
            tenant_id    UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            from_mode    VARCHAR(20)  NOT NULL,
            to_mode      VARCHAR(20)  NOT NULL,
            triggered_by VARCHAR(40)  NOT NULL,
            user_id      UUID         NULL,
            reason       VARCHAR(512) NOT NULL,
            created_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
        )
    """)
    op.execute("CREATE INDEX ix_mode_changes_tenant_id ON mode_changes (tenant_id)")

    # ── audit_logs (hypertable on created_at) ──────────────────────────────
    op.execute("""
        CREATE TABLE audit_logs (
            id            UUID        NOT NULL DEFAULT gen_random_uuid(),
            tenant_id     UUID        NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
            user_id       UUID        NULL,
            action        VARCHAR(100) NOT NULL,
            resource_type VARCHAR(100) NOT NULL,
            resource_id   UUID        NOT NULL,
            payload       JSONB       NOT NULL DEFAULT '{}',
            created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (id, created_at)
        )
    """)
    op.execute("CREATE INDEX ix_audit_logs_tenant_id ON audit_logs (tenant_id)")

    # ── §8 composite indexes ───────────────────────────────────────────────
    op.execute("""
        CREATE INDEX ix_workloads_tenant_status_created
            ON workloads (tenant_id, status, created_at DESC)
    """)
    op.execute("""
        CREATE INDEX ix_workloads_tenant_class_created
            ON workloads (tenant_id, workload_class, created_at DESC)
    """)
    op.execute("""
        CREATE INDEX ix_recommendations_workload_rank
            ON recommendations (workload_id, rank)
    """)
    op.execute("""
        CREATE INDEX ix_validation_records_tenant_recorded
            ON validation_records (tenant_id, recorded_at DESC)
    """)
    op.execute("""
        CREATE INDEX ix_carbon_intensity_samples_region_ts
            ON carbon_intensity_samples (region_id, timestamp DESC)
    """)
    op.execute("""
        CREATE INDEX ix_audit_logs_tenant_created
            ON audit_logs (tenant_id, created_at DESC)
    """)

    # ── hypertable conversions ─────────────────────────────────────────────
    op.execute(
        "SELECT create_hypertable('carbon_intensity_samples', 'timestamp')"
    )
    op.execute(
        "SELECT create_hypertable('workload_runs', 'started_at')"
    )
    op.execute(
        "SELECT create_hypertable('validation_records', 'recorded_at')"
    )
    op.execute(
        "SELECT create_hypertable('audit_logs', 'created_at')"
    )


def downgrade() -> None:
    # Drop in reverse dependency order; hypertables drop like regular tables
    op.execute("DROP TABLE IF EXISTS audit_logs CASCADE")
    op.execute("DROP TABLE IF EXISTS validation_records CASCADE")
    op.execute("DROP TABLE IF EXISTS carbon_intensity_samples CASCADE")
    op.execute("DROP TABLE IF EXISTS mode_changes CASCADE")
    op.execute("DROP TABLE IF EXISTS policy_evaluations CASCADE")
    op.execute("DROP TABLE IF EXISTS policies CASCADE")
    op.execute("DROP TABLE IF EXISTS data_requests CASCADE")
    op.execute("DROP TABLE IF EXISTS recommendations CASCADE")
    op.execute("DROP TABLE IF EXISTS calibration_jobs CASCADE")
    op.execute("DROP TABLE IF EXISTS efficiency_profiles CASCADE")
    op.execute("DROP TABLE IF EXISTS workload_runs CASCADE")
    op.execute("DROP TABLE IF EXISTS workload_profiles CASCADE")
    op.execute("DROP TABLE IF EXISTS workloads CASCADE")
    op.execute("DROP TABLE IF EXISTS api_keys CASCADE")
    op.execute("DROP TABLE IF EXISTS users CASCADE")
    op.execute("DROP TABLE IF EXISTS regions CASCADE")
    op.execute("DROP TABLE IF EXISTS hardware CASCADE")
    op.execute("DROP TABLE IF EXISTS models CASCADE")
    op.execute("DROP TABLE IF EXISTS tenants CASCADE")
