# AI Carbon Optimization Platform — Design Document

**Status:** Draft v2
**Target:** MVP → Production-scale SaaS
**Stack:** Python/FastAPI · React/TypeScript · PostgreSQL (+ TimescaleDB) · Redis

---

## 1. Design Principles

These are the non-negotiable bets the product is built on. Every architectural and product decision should be checkable against them.

1. **GPU workloads, not general cloud spend.** We are AI-native FinOps. We do not compete on EC2 rightsizing or RDS optimization. Our optimizer understands models, precision, batching, and accelerator utilization — that is our moat.
2. **No low-confidence recommendations.** Below a confidence threshold we suppress the recommendation and ask the customer for better telemetry. A wrong recommendation costs more trust than a missing one.
3. **Customers earn their way up the automation ladder.** Every tenant starts in shadow mode. Promotion to advisory, gated, and autonomous is an explicit, audited action — never a default.
4. **Predicted savings are validated against actuals, transparently.** Every prediction is matched to its outcome. The variance is exposed to the customer in the dashboard. Hiding the gap destroys the trust that makes the product valuable.
5. **Data locality is a first-class objective.** Egress costs and data residency are part of the optimizer's objective function from day one, not retrofitted later.

---

## 2. Overview

### Purpose
A multi-tenant SaaS platform that measures, simulates, optimizes, and (optionally) enforces energy and carbon-footprint decisions for AI workloads. Acts as a **decision-intelligence control plane** between observability tools and execution infrastructure — not a reporting dashboard.

### Positioning
**FinOps-first for GPU workloads, with carbon as a built-in second axis.** Cost is the hook; carbon is the wedge into multi-year ESG-budget renewals.

### Core value
Given an AI workload, the platform recommends — or automatically selects — the optimal combination of:
- **Hardware** (GPU/accelerator type, precision)
- **Region** (cloud region or on-prem cluster)
- **Time** (immediate vs. deferred execution within SLA)
- **Model variant** (where multiple are acceptable)

…minimizing GPU cost and CO₂e while satisfying latency, accuracy, budget, and data-locality constraints.

### Goals (measurable)
- ≥ 30% reduction in GPU cost vs. naive-default baseline (the dollar hook)
- ≥ 20% reduction in CO₂e per workload vs. naive-default baseline
- 100% SLA compliance on latency, accuracy, cost, and data-locality constraints
- Predicted-vs-actual variance < 15% within 90 days of customer onboarding
- Explainable decisions (every recommendation includes reasoning + counterfactual)
- Audit-ready ESG reports (CDP, TCFD, EU CSRD aligned)

### Baseline methodology
"Reduction" is measured against the **naive-default baseline**: the configuration the customer's existing scheduler / cloud default would have selected without our intervention. This is computed at submission time and stored alongside the recommendation. We deliberately do not use counterfactual modeling ("what would have happened in another universe") — naive-default is provable, auditable, and defensible against competitive math.

### Users
| Role | Primary use |
|------|-------------|
| ML platform engineer | Integrate via SDK/CI, configure SLAs |
| Infra/DevOps | Connect telemetry sources, manage policies |
| FinOps lead | Own the cost-savings narrative, primary buyer |
| ESG / Sustainability officer | Consume reports, set carbon budgets, renewal driver |

### Non-goals (MVP)
- Real-time sub-second inference routing (deferred to v2)
- Cross-cloud automated workload migration (deferred to v2)
- Custom hardware procurement recommendations
- Carbon offset / REC purchasing
- General cloud cost optimization (out of scope by principle #1)

---

## 3. Operational Modes

Every tenant operates in exactly one mode at any time. Mode is set per-policy or globally; promotion is logged in the audit trail.

| Mode | What the platform does | What the customer sees | Default for |
|------|------------------------|------------------------|-------------|
| **Shadow** | Observes real workloads, generates recommendations, **takes no action**, logs hypothetical savings | "If you had used us, you would have saved $X and Y kg CO₂e" — cumulative dashboard | All new tenants, first 30 days |
| **Advisory** | Surfaces recommendations to the user; user manually applies them via UI/API/CI | Inbox of pending recommendations with one-click apply | Most paid customers |
| **Gated** | Auto-applies recommendations within pre-approved policy classes; flags out-of-policy ones for human approval | Approval queue + automated decisions log | Mature deployments |
| **Autonomous** | Fully automated within policy guardrails | Decision log only; alerts on anomalies | Rare, high-trust deployments |

**Promotion ladder.** Tenants move shadow → advisory → gated → autonomous. Demotion can happen automatically if predicted-vs-actual variance exceeds a threshold or if SLA violations occur. The promotion event is a first-class audited action requiring admin role.

**Why shadow mode is the default onboarding.** It is the land-and-expand mechanism: a 30-day shadow trial produces a concrete dollar number for the customer before any configuration risk is taken. This is how POCs close.

---

## 4. Architecture

### High-level zones

```
┌─────────────────────────────────────────────────────────────┐
│  Clients: React dashboard · REST API/SDK · CLI · Schedulers │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTPS + JWT
┌──────────────────────────▼──────────────────────────────────┐
│  API Gateway: auth, rate limit, tenant routing, mode check  │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│  Core services (FastAPI)                                    │
│  ┌──────────┐ ┌─────────┐ ┌────────────┐ ┌──────────────┐   │
│  │ Workload │ │ Catalog │ │ Optimizer  │ │ Policy engine│   │
│  └──────────┘ └─────────┘ └────────────┘ └──────────────┘   │
│  ┌──────────────────────┐ ┌─────────────────────────────┐   │
│  │ Carbon Data Service  │ │ Validation Service          │   │
│  │ (cached + adapter)   │ │ (predicted-vs-actual)       │   │
│  └──────────────────────┘ └─────────────────────────────┘   │
└──────────────────────────┬──────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────┐
│  Data: PostgreSQL (OLTP) · TimescaleDB ext. (telemetry)     │
│        Redis (cache + queue) · S3 (reports/artifacts)       │
└──────────────────────────┬──────────────────────────────────┘
                           │
       External: WattTime · Electricity Maps · Cloud APIs
```

### Service breakdown
- **API Gateway** — single FastAPI app at MVP; split per-service in production. Handles auth (JWT), rate limiting (per-tenant), tenant routing, mode enforcement.
- **Workload Service** — ingests job submissions, classifies workloads, persists profiles, manages lifecycle.
- **Catalog Service** — model and hardware registry; efficiency profiles; calibration job orchestration.
- **Optimization Engine** — stateless workers consuming jobs from a queue; runs the multi-objective solver including data-locality term.
- **Policy Engine** — evaluates tenant rules; enforces operational mode; can block, modify, or approve recommendations.
- **Carbon Data Service** — fetches grid intensity from external APIs, caches in Redis, serves to optimizer.
- **Validation Service** — matches predicted outcomes to actuals as runs complete; computes variance; powers the transparency dashboard and triggers automatic mode demotion.
- **Reporting Service** — generates exports (PDF/CSV/JSON) on schedule or on-demand.

### Data layer

| Store | Purpose | When |
|-------|---------|------|
| PostgreSQL | OLTP — tenants, users, workloads, recommendations, policies, audit | All environments |
| TimescaleDB extension on Postgres | Time-series — carbon intensity samples, workload telemetry, validation actuals | From day one (extension is free, low switching cost) |
| Redis | Carbon-data cache, job queue, rate limit counters, session state | All environments |
| S3 (or compatible) | Generated reports, large export artifacts, calibration job outputs | All environments |

**Why TimescaleDB from day one.** Carbon-intensity samples alone — 5-min granularity × 50 regions = ~5M rows/year. Add per-workload telemetry across 100 customers and you reach billions within 18 months. TimescaleDB hypertables on `(time, tenant_id, region)` keep this performant without a separate ClickHouse stack. If/when scale demands it, migrating telemetry to ClickHouse is a defined cutover, not a rewrite.

### Deployment

| Environment | Backend | Frontend | DB | Queue |
|-------------|---------|----------|-----|-------|
| MVP | Fly.io or small ECS (Docker) | Vercel | Managed Postgres + Timescale | Redis (RQ or Celery) |
| Production | ECS / Kubernetes | Vercel / CloudFront | RDS Postgres + Timescale + read replica | SQS or Kafka |

Render is a viable alternative for MVP backend but its worker model is rigid for our async optimizer + telemetry-refresh workload. Fly.io's machines or ECS Fargate scale workers more naturally and the migration path to production is shorter.

Multi-tenancy: shared schema with `tenant_id` foreign key on every table; row-level isolation enforced at the ORM layer.

---

## 5. Components

### 5.1 Workload Profiler

**Inputs:** job metadata (model, framework, batch size, data size, source region, expected duration), runtime telemetry (optional).

**Outputs:** energy estimate (kWh), CO₂e estimate (kg), cost estimate ($), confidence score.

**Estimation strategy (in order):**
1. **Telemetry-based** (`source: telemetry`) — actual power draw × duration from DCGM, CloudWatch, or our agent. Confidence: 0.9–1.0.
2. **Catalog lookup** (`source: model_estimate`) — `(model, hardware)` efficiency profile × utilization assumption. Confidence: 0.6–0.85.
3. **Architectural similarity** (`source: similarity_estimate`) — interpolate from nearest neighbor in catalog by parameter count + architecture family. Confidence: 0.4–0.6.
4. **Fallback default** (`source: fallback`) — vendor TDP × utilization heuristic. Confidence: 0.2–0.4.

**Suppression rule.** If confidence < 0.5 (configurable per-tenant), the optimizer **does not produce a recommendation**. Instead it returns a `data_request` response telling the customer exactly what telemetry would unblock the recommendation (install agent, enable DCGM, run calibration job). This is a direct expression of design principle #2.

### 5.2 Workload Classification

Workloads are classified at submission time. Class determines which dimensions the optimizer is allowed to vary and how aggressively.

| Class | Temporal flexibility | Region flexibility | Hardware flexibility | Notes |
|-------|---------------------|--------------------|--------------------|-------|
| `latency_critical_inference` | None | Within latency budget only | Within latency budget only | User-facing serving |
| `background_inference` | High (hours) | Full (subject to data locality) | High | Batch scoring, embeddings, async |
| `training` | High (hours-to-day) | Limited by data gravity | High | Largest carbon/cost wins live here |
| `fine_tuning` | Medium (hours) | Limited by data gravity | High | Often interactive — be conservative |
| `eval_experiment` | Very high | Full | Full | Often interruptible; aggressive optimization |

The optimizer reads the class and applies class-specific weights and constraint tightness. Customers can override the classification per workload.

### 5.3 Model-Hardware Catalog

The catalog is the heart of the estimation pipeline. Public benchmarks cover roughly 30% of real-world `(model, hardware)` combinations — the long tail is the hard problem.

**Four-layer seeding strategy:**

1. **Layer A — Seed (public data).** MLCommons benchmarks, NVIDIA/AMD datasheets, peer-reviewed measurement studies (e.g. ML.energy, BLOOM-176B paper). Imported as JSON fixtures with provenance metadata. Refreshed quarterly.

2. **Layer B — Similarity inference.** When a tenant submits a workload whose `(model, hardware)` pair is not in the catalog, the system computes the nearest neighbor by:
   - Architecture family match (transformer, CNN, MoE, etc.)
   - Parameter count proximity (log-distance)
   - Precision compatibility
   - Hardware FLOPS class match

   The neighbor's profile is used with a confidence penalty proportional to the distance. The result is logged for review.

3. **Layer C — Calibration jobs.** When confidence is too low and the workload is large/repeating, the system offers to run a calibration job: a short instrumented run on the candidate hardware that measures actual throughput and power draw. Results are written back to the catalog as a measured profile. This is the customer's path to unblocking high-confidence recommendations.

4. **Layer D — Federated telemetry (post-MVP, opt-in).** Privacy-preserving aggregation: customer A's measured profiles improve customer B's recommendations without exposing workload identity. Implemented as differentially-private profile updates contributed back to the shared catalog. **Strictly opt-in**, with clear UX, audit trail, and no PII leakage. Off by default.

**Confidence accounting.** Every stored profile carries `confidence_floor` (lowest acceptable confidence when used) and `last_validated_at`. Profiles older than 6 months degrade in confidence automatically.

### 5.4 Carbon Data Service

**MVP:** static CSV per region (annual average gCO₂/kWh).
**v2:** WattTime (primary) + Electricity Maps (fallback). 5-min cache TTL. Marginal emissions preferred over average.
**v3:** 24h forecast for batch scheduling.

Adapter pattern — single internal interface, multiple provider implementations. Region-to-grid-zone mapping is explicit and customer-overrideable (some customers know their data center is on a specific PPA / zone that differs from the default).

### 5.5 Optimization Engine

**Objective function (MVP):**

```
minimize:   w_cost     * normalized_cost
          + w_carbon   * normalized_co2e
          + w_egress   * normalized_egress_cost
          + w_locality * locality_penalty

subject to: latency  <= sla.max_latency
            cost     <= sla.max_cost
            accuracy >= sla.min_accuracy
            region   IN allowed_regions      (data residency)
            confidence >= tenant.confidence_threshold
```

**Data locality term.** This is principle #5 expressed as code. Two distinct components:

- **Egress cost** — moving training data from `us-east-1` to `eu-west-1` may cost more than the entire energy bill. The optimizer estimates egress (data size × egress $/GB) and includes it in the cost objective.
- **Locality penalty / hard constraint** — data residency requirements (GDPR, HIPAA-equivalent rules, contractual). Configured per-workload as `allowed_regions`. A region outside the allowed set is excluded entirely (hard constraint), not penalized.

The optimizer must know the workload's source data location and size. This is captured at submission time as `data_location` and `data_size_gb` on the Workload record.

**Solver progression:**
- **MVP:** Brute-force search over candidate `(hardware, region, time)` tuples; rank by weighted objective subject to SLA filter.
- **v2:** Constrained MILP via `pulp` or `ortools` for portfolio scheduling (multiple workloads optimized jointly).

**Output contract.** Every recommendation includes:
- Chosen configuration
- Predicted CO₂e, cost, latency, egress cost
- Confidence score
- 2–3 next-best alternatives (counterfactuals)
- Human-readable explanation string
- The naive-default baseline used for the savings number

If confidence < threshold, the response is a `DataRequest` instead of a `Recommendation` (see suppression rule above).

### 5.6 Validation Service

This service makes principle #4 real. It runs continuously.

**Inputs:** completed `WorkloadRun` records with actual measurements.

**Action:** matches each run to its originating `Recommendation`; computes per-metric variance:
```
variance_carbon  = (actual_co2e   - predicted_co2e)   / predicted_co2e
variance_cost    = (actual_cost   - predicted_cost)   / predicted_cost
variance_latency = (actual_latency - predicted_latency) / predicted_latency
```

**Outputs:**
- `ValidationRecord` per run (persisted)
- Rolling 30/90-day variance metrics per tenant, per workload class, per model
- Triggers: if variance > 25% sustained, automatic mode demotion (autonomous → gated → advisory)
- Public per-tenant transparency dashboard panel showing the variance distribution

The variance dashboard is shown in the customer UI **whether they ask for it or not**. Hiding it would violate the principle.

### 5.7 Policy Engine

**Rule format:** declarative YAML/JSON.
```yaml
- name: max_carbon_per_request
  scope: inference
  hard_limit:
    metric: gco2e_per_request
    operator: "<="
    value: 80
- name: prefer_renewables
  soft_preference:
    weight: 0.3
    expression: "grid_intensity < 200"
- name: data_residency_eu
  hard_limit:
    metric: region.country
    operator: "IN"
    value: ["DE", "FR", "IE", "NL"]
```
Evaluation order: hard limits first (block if violated), then soft preferences modify optimizer scoring. Policies also gate which operational mode is allowed for which workload classes.

### 5.8 Dashboard (frontend)

Pages: Overview · Workloads · Recommendations · Validation · Policies · Reports · Settings.

The **Validation page** is unique to this product and a key principle-#4 surface — it shows the customer how often we are right, broken down by class and model. Most competitors hide this; we lead with it.

Real-time updates via Server-Sent Events (SSE). Charts: Recharts. State: TanStack Query.

### 5.9 API / CI Integrations

- **Python SDK** — wraps REST API; idiomatic for ML pipelines.
- **CLI** — `carbonctl submit ./job.yaml`, `carbonctl status <job_id>`, `carbonctl shadow-report`.
- **GitHub Action** — fail PR if predicted carbon/cost exceeds threshold.
- **Kubeflow / Airflow operators** — pre-step that consults optimizer before kicking off training.

---

## 6. Platform Observability (our own)

We sell understanding; we must understand ourselves. This is non-negotiable infrastructure, not a "nice to have."

| Layer | Tool | What we capture |
|-------|------|-----------------|
| Logging | `structlog` → JSON → log aggregator | Every API request, every solver run, every policy evaluation |
| Tracing | OpenTelemetry → Honeycomb or Grafana Cloud (free tier viable at MVP) | End-to-end span from API submission through optimizer through policy → response |
| Metrics | Prometheus + Grafana | Per-tenant: recommendations generated, applied, suppressed (low confidence), variance distribution, p50/p95 solver latency |
| Errors | Sentry | All unhandled exceptions, with tenant context |

**Critical metric: predicted-vs-actual variance per tenant per model.** When a customer says "your numbers are wrong," we need data to confirm or refute it within 60 seconds. This metric is also the trigger for automatic mode demotion (see Validation Service).

**Tenant-scoped alerting.** Variance regression on a specific customer triggers an internal alert before they notice. Solver latency creep, carbon-data-feed staleness, and queue backlogs are paged.

---

## 7. API Endpoints

Base: `/api/v1`. All endpoints require `Authorization: Bearer <jwt>` or `X-API-Key`.

### Auth
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/auth/login` | Email + password → JWT |
| POST | `/auth/refresh` | Refresh token → new JWT |
| POST | `/auth/api-keys` | Create programmatic API key |

### Workloads
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/workloads` | Submit workload for analysis/optimization |
| GET | `/workloads` | List workloads (paginated, filterable by class/status) |
| GET | `/workloads/{id}` | Get workload detail + current status |
| GET | `/workloads/{id}/recommendation` | Get optimizer output (or `data_request` if low confidence) |
| POST | `/workloads/{id}/execute` | Apply recommendation (allowed only in advisory+ mode) |
| POST | `/workloads/{id}/runs` | Report actual run outcome (used by agents/integrations) |
| DELETE | `/workloads/{id}` | Cancel pending workload |

### Mode & validation
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/tenants/me/mode` | Get current mode and policy-class overrides |
| POST | `/tenants/me/mode` | Promote/demote mode (admin only, audited) |
| GET | `/validation/summary` | Tenant-wide predicted-vs-actual variance |
| GET | `/validation/by-class` | Variance broken down by workload class |
| GET | `/validation/by-model` | Variance broken down by model |

### Catalog
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/catalog/models` | List supported models |
| GET | `/catalog/hardware` | List supported hardware |
| GET | `/catalog/profiles` | Query efficiency profiles |
| POST | `/catalog/calibration-jobs` | Request a calibration run for an unmeasured pair |
| GET | `/catalog/calibration-jobs/{id}` | Calibration status |

### Carbon data
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/carbon/intensity?region=&at=` | Current/historical grid intensity |
| GET | `/carbon/forecast?region=&hours=` | Forward-looking forecast (v2) |
| GET | `/carbon/regions` | Supported regions |

### Policies
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/policies` | List tenant policies |
| POST | `/policies` | Create policy |
| PUT | `/policies/{id}` | Update policy |
| DELETE | `/policies/{id}` | Delete policy |
| POST | `/policies/{id}/dry-run` | Test policy against historical workloads |

### Reports
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/reports/summary?from=&to=` | Aggregate metrics for period |
| GET | `/reports/shadow-savings` | Hypothetical savings while in shadow mode |
| POST | `/reports/export` | Generate audit export (returns job_id) |
| GET | `/reports/exports/{id}` | Download generated export |

### Webhooks
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/webhooks` | Register webhook URL |
| Event types | | `workload.completed`, `recommendation.ready`, `data_request.issued`, `policy.violation`, `mode.changed`, `validation.regression` |

---

## 8. Data Models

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

### Indexes (critical)
- `workloads (tenant_id, status, created_at desc)`
- `workloads (tenant_id, workload_class, created_at desc)`
- `recommendations (workload_id, rank)`
- `validation_records (tenant_id, recorded_at desc)` — Timescale hypertable
- `carbon_intensity_samples (region_id, timestamp desc)` — Timescale hypertable
- `audit_logs (tenant_id, created_at desc)` — Timescale hypertable

---

## 9. Folder Structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint
│   │   ├── config.py                # Pydantic settings
│   │   ├── deps.py                  # DI: db session, auth, tenant, mode
│   │   ├── api/
│   │   │   ├── v1/
│   │   │   │   ├── auth.py
│   │   │   │   ├── workloads.py
│   │   │   │   ├── mode.py
│   │   │   │   ├── validation.py
│   │   │   │   ├── catalog.py
│   │   │   │   ├── carbon.py
│   │   │   │   ├── policies.py
│   │   │   │   ├── reports.py
│   │   │   │   └── webhooks.py
│   │   │   └── router.py
│   │   ├── core/
│   │   │   ├── auth.py              # JWT, hashing
│   │   │   ├── security.py          # API key validation
│   │   │   ├── tenancy.py           # tenant scoping helpers
│   │   │   ├── mode.py              # operational-mode enforcement
│   │   │   ├── observability.py     # structlog, OTel setup
│   │   │   └── exceptions.py
│   │   ├── services/
│   │   │   ├── workload_service.py
│   │   │   ├── classifier.py        # workload classification
│   │   │   ├── catalog_service.py
│   │   │   ├── calibration_service.py
│   │   │   ├── similarity.py        # nearest-neighbor profile inference
│   │   │   ├── carbon_service.py
│   │   │   ├── optimizer/
│   │   │   │   ├── engine.py
│   │   │   │   ├── solvers/
│   │   │   │   │   ├── brute_force.py
│   │   │   │   │   └── milp.py      # v2
│   │   │   │   ├── locality.py      # egress + residency logic
│   │   │   │   ├── confidence.py    # suppression decisions
│   │   │   │   └── scoring.py
│   │   │   ├── policy/
│   │   │   │   ├── engine.py
│   │   │   │   ├── dsl.py
│   │   │   │   └── evaluator.py
│   │   │   ├── validation_service.py # predicted-vs-actual
│   │   │   └── reporting_service.py
│   │   ├── adapters/
│   │   │   ├── carbon/
│   │   │   │   ├── base.py
│   │   │   │   ├── static.py        # MVP
│   │   │   │   ├── wattime.py
│   │   │   │   └── electricity_maps.py
│   │   │   ├── telemetry/
│   │   │   │   ├── dcgm.py
│   │   │   │   └── cloudwatch.py
│   │   │   └── notifications/
│   │   │       ├── webhook.py
│   │   │       └── email.py
│   │   ├── models/                  # SQLAlchemy ORM
│   │   │   ├── base.py
│   │   │   ├── tenant.py
│   │   │   ├── user.py
│   │   │   ├── workload.py
│   │   │   ├── catalog.py
│   │   │   ├── calibration.py
│   │   │   ├── carbon.py
│   │   │   ├── policy.py
│   │   │   ├── validation.py
│   │   │   ├── mode_change.py
│   │   │   └── audit.py
│   │   ├── schemas/                 # Pydantic
│   │   │   ├── workload.py
│   │   │   ├── recommendation.py
│   │   │   ├── data_request.py
│   │   │   ├── catalog.py
│   │   │   ├── carbon.py
│   │   │   ├── policy.py
│   │   │   ├── validation.py
│   │   │   └── report.py
│   │   ├── workers/
│   │   │   ├── optimizer_worker.py
│   │   │   ├── validation_worker.py # matches actuals to predictions
│   │   │   ├── calibration_worker.py
│   │   │   └── reporting_worker.py
│   │   └── db/
│   │       ├── session.py
│   │       └── migrations/          # Alembic (incl. Timescale setup)
│   ├── tests/
│   │   ├── unit/
│   │   ├── integration/
│   │   └── fixtures/
│   ├── seed/
│   │   ├── models.json              # public-benchmark seed
│   │   ├── hardware.json
│   │   ├── efficiency_profiles.json
│   │   └── regions.csv
│   ├── pyproject.toml
│   ├── Dockerfile
│   └── README.md
│
├── frontend/
│   ├── src/
│   │   ├── main.tsx
│   │   ├── App.tsx
│   │   ├── routes/
│   │   │   ├── overview.tsx
│   │   │   ├── workloads/
│   │   │   ├── recommendations/
│   │   │   ├── validation/          # principle #4 surface
│   │   │   ├── policies/
│   │   │   ├── reports/
│   │   │   └── settings/
│   │   ├── components/
│   │   │   ├── charts/
│   │   │   ├── tables/
│   │   │   ├── forms/
│   │   │   ├── mode-banner/         # always-visible operational mode
│   │   │   └── layout/
│   │   ├── lib/
│   │   │   ├── api.ts               # typed client
│   │   │   ├── auth.ts
│   │   │   └── sse.ts
│   │   ├── hooks/
│   │   ├── types/                   # generated from OpenAPI
│   │   └── styles/
│   ├── package.json
│   ├── vite.config.ts
│   ├── tsconfig.json
│   └── Dockerfile
│
├── sdk/
│   ├── python/
│   │   ├── carbon_sdk/
│   │   │   ├── __init__.py
│   │   │   ├── client.py
│   │   │   └── models.py
│   │   ├── tests/
│   │   └── pyproject.toml
│   └── typescript/
│
├── cli/
│   ├── carbonctl/
│   │   ├── main.py
│   │   ├── commands/
│   │   │   ├── submit.py
│   │   │   ├── status.py
│   │   │   ├── shadow_report.py
│   │   │   └── report.py
│   │   └── config.py
│   └── pyproject.toml
│
├── agent/                           # on-prem telemetry agent (Go, post-MVP)
│   └── README.md
│
├── integrations/
│   ├── github-action/
│   ├── kubeflow-operator/
│   └── airflow-provider/
│
├── infra/
│   ├── docker-compose.yml
│   ├── fly.toml                     # MVP deploy
│   └── terraform/                   # production
│
├── docs/
│   ├── DESIGN.md                    # this file
│   ├── PRINCIPLES.md                # standalone, for the team
│   ├── API.md                       # OpenAPI-generated
│   ├── POLICY_DSL.md
│   ├── METHODOLOGY.md               # baseline + variance methodology, public
│   └── DEPLOYMENT.md
│
└── README.md
```

---

## 10. Future Improvements

### Near-term (post-MVP, 3–6 months)
- **Real-time carbon-aware inference routing** — sub-100ms region selection via edge-cached intensity data.
- **WattTime + Electricity Maps integration** with marginal emissions and 24h forecasts.
- **MILP solver** for portfolio scheduling across multiple workloads.
- **Telemetry agent** (open-source Go binary) for on-prem / bare-metal energy collection via DCGM.
- **Dynamic batching optimizer** for inference workloads.
- **Per-workload-class promotion** — letting customers go autonomous on `eval_experiment` while staying gated on `training`.

### Medium-term (6–12 months)
- **Cross-cloud workload migration** — automated job relocation between AWS/GCP/Azure regions.
- **Model distillation recommendations** — suggest smaller models when accuracy SLA permits.
- **Federated benchmark network (Layer D)** — privacy-preserving aggregate efficiency data across tenants, opt-in.
- **Embodied carbon accounting** — include hardware manufacturing footprint amortized over lifetime.
- **Multi-region active-active deployment** for low-latency optimizer calls.
- **SOC 2 Type II + ISO 27001** certification.

### Long-term (12+ months)
- **PPA / renewable matching** — schedule against tenant's own renewable energy contracts.
- **Carbon credit / offset marketplace integration** for residual emissions.
- **Hardware procurement advisor** — recommend next-cycle GPU purchases based on workload mix.
- **Regulatory compliance auto-filing** — direct submission to CDP, EU CSRD portals.
- **Carbon-aware model training** — gradient checkpointing / precision adjustment driven by live grid signals.
- **Self-hosted enterprise edition** for regulated industries (finance, healthcare, gov).

### Explicit research questions (not commitments)
- Whether RL-based fleet scheduling outperforms MILP + heuristics enough to justify the complexity. Treat as research, not roadmap.
- Whether to open-source the telemetry agent and policy DSL to drive adoption while keeping the optimizer proprietary.
- Whether savings-share pricing aligns better than seat-based at the enterprise tier.

### Open architectural questions
- Whether to expose the optimizer as a separate service from day one (vs. in-process at MVP) — depends on first design partner workload volume.
- Migration path from TimescaleDB to ClickHouse if telemetry volumes exceed Postgres scaling envelope (likely not before 18 months).
