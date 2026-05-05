# DESIGN — Data models slice (§8)

> Authoritative excerpt from `DESIGN.md`. Do not read `DESIGN.md` directly.

---

## §8 Data Models

PostgreSQL via SQLAlchemy 2.x (typed). Time-series tables use TimescaleDB hypertables. Every table includes `id (uuid, pk)`, `tenant_id (uuid, fk)`, `created_at`, `updated_at`.

### Tenant & users
```python
class Tenant:
    id: UUID
    name: str
    plan: Literal["free", "pro", "enterprise"]
    operational_mode: Literal["shadow", "advisory", "gated", "autonomous"]
    confidence_threshold: float  # default 0.5
    settings: JSONB

class User:
    id: UUID
    tenant_id: UUID
    email: str
    role: Literal["admin", "engineer", "esg_viewer"]
    password_hash: str

class ApiKey:
    id: UUID
    tenant_id: UUID
    key_hash: str
    name: str
    last_used_at: datetime | None
```

### Workloads
```python
class Workload:
    id: UUID
    tenant_id: UUID
    name: str
    workload_class: Literal[
        "latency_critical_inference",
        "background_inference",
        "training",
        "fine_tuning",
        "eval_experiment",
    ]
    model_id: UUID                 # FK to catalog.models
    framework: str
    status: Literal["pending", "analyzing", "ready", "running", "completed", "failed", "data_requested"]
    submitted_config: JSONB        # original requested hardware/region/time
    sla: JSONB                     # {max_latency_ms, max_cost_usd, min_accuracy}
    data_location: str             # source region of training/inference data
    data_size_gb: float            # for egress cost calculation
    allowed_regions: list[str]     # data residency hard constraint
    metadata: JSONB

class WorkloadProfile:
    id: UUID
    workload_id: UUID
    estimated_energy_kwh: float
    estimated_co2e_kg: float
    estimated_cost_usd: float
    estimated_egress_cost_usd: float
    confidence: float              # 0.0–1.0
    source: Literal["telemetry", "model_estimate", "similarity_estimate", "fallback"]
    similarity_neighbor_id: UUID | None  # if similarity_estimate

class WorkloadRun:                 # TimescaleDB hypertable on (started_at, tenant_id)
    id: UUID
    workload_id: UUID
    started_at: datetime
    finished_at: datetime | None
    actual_energy_kwh: float | None
    actual_co2e_kg: float | None
    actual_cost_usd: float | None
    actual_egress_cost_usd: float | None
    actual_latency_ms: float | None
    hardware_used: str
    region: str
```

### Catalog
```python
class Model:
    id: UUID
    name: str                      # e.g. "llama-3-70b"
    family: str                    # e.g. "llama"
    architecture: str              # "transformer", "cnn", "moe"
    parameter_count: int
    framework: str
    default_precision: Literal["fp32", "fp16", "bf16", "int8", "int4"]

class Hardware:
    id: UUID
    vendor: str
    model: str                     # e.g. "A100-80GB"
    tdp_watts: int
    flops_fp16: float
    flops_int8: float
    memory_gb: int
    memory_bandwidth_gbps: float
    flops_class: str               # for similarity matching

class EfficiencyProfile:
    id: UUID
    model_id: UUID
    hardware_id: UUID
    precision: str
    throughput_per_sec: float
    avg_utilization: float
    flops_per_watt: float
    confidence_floor: float
    source: Literal["public_benchmark", "vendor_datasheet", "calibration", "federated"]
    source_url: str | None
    measured_at: datetime
    last_validated_at: datetime

class CalibrationJob:
    id: UUID
    tenant_id: UUID
    model_id: UUID
    hardware_id: UUID
    status: Literal["queued", "running", "completed", "failed"]
    result_profile_id: UUID | None
    requested_by_workload_id: UUID | None
```

### Carbon
```python
class Region:
    id: UUID
    code: str                      # e.g. "us-east-1"
    name: str
    country: str                   # for residency policies
    grid_zone: str                 # WattTime balancing authority
    latitude: float
    longitude: float
    egress_cost_per_gb: JSONB      # destination → $/GB

class CarbonIntensitySample:       # TimescaleDB hypertable on (timestamp, region_id)
    id: UUID
    region_id: UUID
    timestamp: datetime
    gco2_per_kwh: float
    type: Literal["average", "marginal"]
    source: str                    # "wattime", "electricitymaps", "static"
```

### Optimization, validation & policy
```python
class Recommendation:
    id: UUID
    workload_id: UUID
    rank: int                      # 1 = best
    config: JSONB                  # {hardware_id, region, scheduled_at, precision}
    predicted_co2e_kg: float
    predicted_cost_usd: float
    predicted_egress_cost_usd: float
    predicted_latency_ms: float
    confidence: float
    explanation: str
    naive_default_baseline: JSONB  # the configuration we are saving against
    counterfactual_alternatives: JSONB
    generated_at: datetime

class DataRequest:                 # issued when confidence too low
    id: UUID
    workload_id: UUID
    reason: str                    # "no_telemetry", "no_catalog_match", etc.
    suggested_action: str          # "install_dcgm_agent" | "run_calibration" | "expand_allowed_regions"
    blocking_recommendation: bool
    created_at: datetime

class ValidationRecord:            # TimescaleDB hypertable on (recorded_at, tenant_id)
    id: UUID
    workload_run_id: UUID
    recommendation_id: UUID
    variance_co2e: float           # (actual - predicted) / predicted
    variance_cost: float
    variance_latency: float
    recorded_at: datetime

class Policy:
    id: UUID
    tenant_id: UUID
    name: str
    enabled: bool
    rules: JSONB
    enforcement_mode: Literal["shadow", "advisory", "gated", "autonomous"]
    workload_class_scope: list[str] | None  # null = all classes

class PolicyEvaluation:
    id: UUID
    workload_id: UUID
    policy_id: UUID
    result: Literal["pass", "soft_violation", "hard_violation"]
    details: JSONB
    evaluated_at: datetime

class ModeChange:                  # audited promotion/demotion log
    id: UUID
    tenant_id: UUID
    from_mode: str
    to_mode: str
    triggered_by: Literal["user_action", "auto_demotion_variance", "auto_demotion_sla"]
    user_id: UUID | None
    reason: str
    created_at: datetime
```

### Audit
```python
class AuditLog:                    # TimescaleDB hypertable on (created_at, tenant_id)
    id: UUID
    tenant_id: UUID
    user_id: UUID | None
    action: str                    # "policy.created", "workload.executed", "mode.promoted", etc.
    resource_type: str
    resource_id: UUID
    payload: JSONB
    created_at: datetime
```

---

## §8 Indexes (critical)

- `workloads (tenant_id, status, created_at desc)`
- `workloads (tenant_id, workload_class, created_at desc)`
- `recommendations (workload_id, rank)`
- `validation_records (tenant_id, recorded_at desc)` — Timescale hypertable
- `carbon_intensity_samples (region_id, timestamp desc)` — Timescale hypertable
- `audit_logs (tenant_id, created_at desc)` — Timescale hypertable

---

## Hypertable setup note

Alembic doesn't know Timescale. Use raw SQL via `op.execute("SELECT create_hypertable(...)")` for:
- `WorkloadRun` on `(started_at, tenant_id)`
- `CarbonIntensitySample` on `(timestamp, region_id)`
- `ValidationRecord` on `(recorded_at, tenant_id)`
- `AuditLog` on `(created_at, tenant_id)`
