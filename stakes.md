# Arbiter — Build Stakes

> Claude Code: Load this file, read all 5 feature specs, and build each one in sequence.
> Do not modify DESIGN.md or any other existing artifact.
> Each feature maps to a specific gap identified in the USP analysis.

---

## Context

**Product:** Arbiter — AI Carbon Optimization Platform
**Stack:** Python/FastAPI · React/TypeScript · PostgreSQL (+ TimescaleDB) · Redis
**Folder reference:** See `DESIGN.md` section 9 for canonical folder structure.
**Rule:** Do not change any existing file unless the spec explicitly says to extend it.

---

## Feature 1 — Cross-Hardware Abstraction

**Status in DESIGN.md:** Mostly satisfied. Architecture supports it but TPUs and custom ASICs are not explicitly wired in.

**Build task:**

Extend the hardware adapter layer to be fully vendor-agnostic across NVIDIA GPUs, AMD GPUs, and Google TPUs.

### Files to create

```
backend/app/adapters/hardware/
    base.py          # Abstract base: get_available_units(), get_price_per_hour(), get_flops_class()
    nvidia.py        # NVIDIA implementation (A100, H100, etc.)
    amd.py           # AMD implementation (MI300X, MI250, etc.)
    tpu.py           # Google TPU implementation (v4, v5e, etc.)
    registry.py      # HardwareRegistry: maps vendor string → adapter; used by optimizer engine
```

### Spec

- `base.py` must define an abstract class `HardwareAdapter` with:
  - `vendor: str`
  - `async def get_available_units(region: str) -> list[HardwareUnit]`
  - `async def get_price_per_hour(unit_id: str, region: str) -> float`
  - `def get_flops_class(unit_id: str) -> str`
- `HardwareUnit` dataclass: `id`, `vendor`, `model`, `region`, `available`, `price_per_hour`, `flops_fp16`, `tdp_watts`
- `registry.py` must expose `HardwareRegistry` with `register(adapter)` and `get_all_units(region)` that fans out across all registered adapters concurrently (`asyncio.gather`)
- Each implementation must read from env vars for API credentials (never hardcoded)
- `tpu.py` must handle TPU pod slices as individual schedulable units
- Wire `HardwareRegistry` into `backend/app/services/optimizer/engine.py` as a dependency (extend, do not rewrite)

---

## Feature 2 — Intent-Aware Request Routing

**Status in DESIGN.md:** Gap. Workload classification exists but model-variant routing does not. Optimizer does not select across model tiers.

**Build task:**

Build an intent-aware routing layer that evaluates prompt/workload complexity before model selection and routes to the cheapest capable model variant.

### Files to create

```
backend/app/services/routing/
    __init__.py
    intent_scorer.py     # Scores prompt/workload complexity 0.0–1.0
    model_router.py      # Routes to model tier based on score + SLA
    tier_config.py       # Defines model tiers and thresholds (config-driven)

backend/app/schemas/routing.py   # RoutingDecision, ModelTier, IntentScore schemas
```

### Spec

**`intent_scorer.py`**
- `IntentScorer.score(workload: Workload) -> IntentScore`
- `IntentScore`: `value: float (0.0–1.0)`, `signals: dict`, `method: str`
- Scoring signals (weighted sum):
  - `token_estimate`: derived from `data_size_gb` and workload class
  - `workload_class_weight`: `eval_experiment=0.2`, `background_inference=0.3`, `fine_tuning=0.6`, `training=0.8`, `latency_critical_inference=0.9`
  - `sla_tightness`: normalised from `sla.min_accuracy` and `sla.max_latency_ms`
- Score < 0.35 → "simple", 0.35–0.70 → "moderate", > 0.70 → "complex"

**`tier_config.py`**
- `ModelTier` dataclass: `name`, `min_complexity`, `max_complexity`, `model_ids: list[str]`, `cost_weight: float`
- Default tiers loaded from `ARBITER_TIER_CONFIG` env var (JSON) with fallback to hardcoded defaults:
  - `simple`: models with low cost_weight, complexity 0.0–0.35
  - `moderate`: mid-tier models, complexity 0.35–0.70
  - `complex`: high-capability models, complexity 0.70–1.0
- Tiers are tenant-overrideable via `Tenant.settings["tier_overrides"]`

**`model_router.py`**
- `ModelRouter.route(workload: Workload, score: IntentScore) -> RoutingDecision`
- `RoutingDecision`: `recommended_model_id`, `tier`, `score`, `rationale: str`, `alternatives: list`
- Must respect `workload.sla.min_accuracy` — never route to a tier that cannot satisfy accuracy SLA
- Must emit a structured log entry per routing decision (use `structlog`)
- Exposes `POST /api/v1/workloads/{id}/route` — returns `RoutingDecision` (add to `backend/app/api/v1/workloads.py`)

---

## Feature 3 — Green Compute Dashboard

**Status in DESIGN.md:** Carbon tracking exists in backend. Frontend dashboard page exists but "Green Compute" panel is not explicitly built out as a named, standalone surface.

**Build task:**

Build the Green Compute dashboard page as a React component with live carbon metrics, per-workload CO₂e, and grid intensity visualisation.

### Files to create

```
frontend/src/routes/green-compute/
    index.tsx                  # Page entry, layout, SSE subscription
    CarbonSummaryPanel.tsx     # Total CO₂e saved vs naive baseline, 30/90 day trend
    GridIntensityMap.tsx       # Region grid intensity heatmap (Recharts or SVG)
    WorkloadCarbonTable.tsx    # Per-workload CO₂e: predicted vs actual, variance
    SavingsTicker.tsx          # Animated real-time cumulative savings counter

frontend/src/components/charts/
    CarbonTrendChart.tsx       # Reusable 30-day CO₂e trend line chart (Recharts)
    IntensityGauge.tsx         # Single-region intensity gauge component
```

### Spec

- Page subscribes to SSE endpoint `/api/v1/sse/carbon` for live grid intensity updates
- `CarbonSummaryPanel` fetches from `GET /api/v1/reports/summary` and `GET /api/v1/validation/summary`
- `WorkloadCarbonTable` fetches from `GET /api/v1/workloads` and maps to their `ValidationRecord`
- `GridIntensityMap` renders a table of regions with colour-coded intensity bands:
  - `< 100 gCO₂/kWh` → green
  - `100–300` → yellow
  - `> 300` → red
- `SavingsTicker` animates up from the last stored value on mount (CSS counter animation)
- All components use `TanStack Query` for data fetching and cache invalidation
- Follow existing component structure in `frontend/src/components/`
- Add route to `frontend/src/App.tsx` at path `/green-compute`
- Add nav link in `frontend/src/components/layout/` sidebar

**SSE backend endpoint to create:**
```
backend/app/api/v1/sse.py   # GET /sse/carbon — streams CarbonIntensitySample events per region
```

---

## Feature 4 — Automated Unit Economics Attribution

**Status in DESIGN.md:** Cost is tracked per workload. Gap: no mapping from workload cost to business outcomes (e.g. cost per successful customer interaction).

**Build task:**

Add a business-metric hook system that lets customers tag workloads with outcome events, then computes "cost per outcome" attribution automatically.

### Files to create

```
backend/app/models/unit_economics.py      # ORM: BusinessMetric, OutcomeEvent, CostAttribution
backend/app/schemas/unit_economics.py     # Pydantic schemas
backend/app/services/unit_economics_service.py
backend/app/api/v1/unit_economics.py      # REST endpoints
backend/app/workers/attribution_worker.py # Async: matches runs to outcomes, computes attribution
```

### Spec

**Data models (`unit_economics.py`)**

```python
class BusinessMetric:
    id: UUID
    tenant_id: UUID
    name: str          # e.g. "successful_customer_interaction"
    unit: str          # e.g. "interaction", "query", "document"
    description: str

class OutcomeEvent:    # TimescaleDB hypertable on (occurred_at, tenant_id)
    id: UUID
    tenant_id: UUID
    metric_id: UUID
    workload_run_id: UUID | None   # linked run, if known
    external_id: str | None        # customer's own event ID
    value: float                   # e.g. 1.0 per interaction, or revenue amount
    metadata: JSONB
    occurred_at: datetime

class CostAttribution:             # computed by attribution_worker
    id: UUID
    tenant_id: UUID
    metric_id: UUID
    period_start: datetime
    period_end: datetime
    total_cost_usd: float
    total_co2e_kg: float
    total_outcome_value: float
    cost_per_unit: float           # total_cost_usd / total_outcome_value
    co2e_per_unit: float
    workload_count: int
    computed_at: datetime
```

**API endpoints (`unit_economics.py`)**

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/unit-economics/metrics` | Define a new business metric |
| GET | `/unit-economics/metrics` | List metrics |
| POST | `/unit-economics/events` | Ingest outcome event(s) (bulk accepted) |
| GET | `/unit-economics/attribution` | Cost-per-unit report (`?metric_id=&from=&to=`) |
| GET | `/unit-economics/attribution/trend` | Week-over-week cost-per-unit trend |

**Attribution worker (`attribution_worker.py`)**
- Runs on a schedule (every 1h) and on-demand via queue message
- Joins `WorkloadRun` → `OutcomeEvent` on `workload_run_id` (direct) or time-window overlap (fallback: events within run's `started_at`–`finished_at`)
- Writes `CostAttribution` record per metric per day
- Emits webhook event `attribution.computed` when new period is written

**Add to `backend/app/api/router.py`:** include `unit_economics` router.

---

## Feature 5 — Edge-to-Cloud Orchestration

**Status in DESIGN.md:** Deferred to v2. Telemetry agent noted as near-term. Edge scheduling is not in MVP scope.

**Build task:**

Build the foundation: an edge node registration system and a unified scheduling interface that treats edge and cloud as a single pool for the optimizer.

### Files to create

```
backend/app/models/edge.py               # ORM: EdgeNode, EdgeHeartbeat, EdgeWorkloadAssignment
backend/app/schemas/edge.py
backend/app/services/edge_service.py     # Registration, heartbeat, capacity reporting
backend/app/api/v1/edge.py               # REST endpoints for edge agents to call home
backend/app/adapters/hardware/edge.py    # EdgeHardwareAdapter — implements HardwareAdapter from Feature 1

agent/
    README.md           # Already exists — extend with registration instructions
    registration.md     # New: step-by-step agent registration guide
```

### Spec

**Data models (`edge.py`)**

```python
class EdgeNode:
    id: UUID
    tenant_id: UUID
    name: str
    location: str                  # physical location / site name
    region_code: str               # maps to Region.code for locality constraints
    status: Literal["online", "offline", "degraded"]
    hardware_profile: JSONB        # list of {vendor, model, count, tdp_watts, flops_fp16}
    last_heartbeat_at: datetime
    registered_at: datetime
    api_key_hash: str              # edge nodes authenticate with a dedicated key

class EdgeHeartbeat:               # TimescaleDB hypertable on (received_at, node_id)
    id: UUID
    node_id: UUID
    received_at: datetime
    available_capacity_pct: float  # 0.0–1.0
    current_load_pct: float
    active_workload_ids: list[UUID]
    metrics: JSONB                 # power draw, memory, temp

class EdgeWorkloadAssignment:
    id: UUID
    workload_id: UUID
    node_id: UUID
    assigned_at: datetime
    status: Literal["assigned", "running", "completed", "failed"]
    result_reported_at: datetime | None
```

**API endpoints (`edge.py`)**

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/edge/nodes/register` | Edge agent self-registers, receives `node_id` |
| POST | `/edge/nodes/{id}/heartbeat` | Agent sends capacity + metrics every 30s |
| GET | `/edge/nodes` | List tenant's edge nodes + status |
| GET | `/edge/nodes/{id}` | Node detail + recent heartbeats |
| POST | `/edge/nodes/{id}/deregister` | Graceful removal |
| GET | `/edge/assignments` | Workloads assigned to edge nodes |

**`EdgeHardwareAdapter` (`adapters/hardware/edge.py`)**
- Implements `HardwareAdapter` from Feature 1
- `get_available_units(region)`: queries `EdgeNode` table for online nodes in `region_code`, returns their hardware profile as `HardwareUnit` list
- `get_price_per_hour`: returns `0.0` for on-prem edge nodes (already paid for) — this makes edge highly attractive to the optimizer on cost axis
- Registered into `HardwareRegistry` automatically on startup

**Optimizer integration:**
- Edge nodes appear in the optimizer's candidate pool alongside cloud hardware
- Locality constraint: if `workload.data_location` matches `EdgeNode.region_code`, edge nodes get a locality bonus (modify `backend/app/services/optimizer/locality.py` to add edge case)
- Extend `Recommendation.config` JSONB to include `"node_type": "edge" | "cloud"` and `"edge_node_id": UUID | null`

---

## Cross-cutting requirements

Apply to all 5 features:

1. **Auth:** All new endpoints require `Authorization: Bearer <jwt>` or `X-API-Key`. Use existing `deps.py` dependency injection.
2. **Tenancy:** Every new ORM model includes `tenant_id (UUID, FK)`. Every query is scoped by tenant. Follow existing pattern.
3. **Audit logging:** Any state-changing action (register, assign, create metric, promote mode) must write to `AuditLog`. Use the existing model.
4. **Observability:** Every new service must import `structlog` and log at entry/exit of key methods. Wrap external calls in OpenTelemetry spans.
5. **Tests:** Create `backend/tests/unit/` and `backend/tests/integration/` files for each feature. Unit tests mock external dependencies. Integration tests use the test database fixture.
6. **Migrations:** Any new ORM model needs an Alembic migration file in `backend/app/db/migrations/`. TimescaleDB hypertables should be created in the migration using `SELECT create_hypertable(...)`.
7. **Do not modify DESIGN.md.** This file (`stakes.md`) is the build spec. `DESIGN.md` is the source of truth for architecture decisions.
