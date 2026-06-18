# AI Carbon Optimization Platform — System Overview

> **Status:** This document describes the system as built through step 22 of
> `docs/PROGRESS.md` (MVP steps 1–15, stakes Features 1–5, and the
> individual-user/RunPod expansion steps 16–22). It is a standalone reference —
> you do not need to read `docs/DESIGN.md` or its slices to understand the
> platform from this file. For day-to-day build work, the design slices
> (`DESIGN.arch.md`, `DESIGN.services.md`, etc.) remain the authoritative
> source for *how to build the next piece*; this document is the authoritative
> source for *how the whole thing fits together right now*.

---

## Part 1 — Plain-language walkthrough

### What this product is

Companies running AI workloads (training a model, fine-tuning, running
inference for a product feature, batch-scoring data) typically pick a GPU,
a cloud region, and a precision (e.g. fp16) once, and never revisit that
choice. That choice is usually wrong in two ways at once: it costs more money
than it needs to, and it produces more carbon emissions than it needs to —
often because a cheaper, greener GPU/region combination would do the job just
as well.

This platform sits alongside that workload. A customer tells it "here's the
job I'm about to run, here's what I'd normally use, here's my latency/cost/
accuracy requirements." The platform estimates what that job will cost in
dollars and CO₂e, then searches for a better `(hardware, region, time,
precision)` combination, and tells the customer how much they'd save — in both
money and carbon — if they switched. Cost is the reason a customer signs up;
carbon savings come along for free as a side effect of the same recommendation,
which is why this is described as "FinOps-first, with carbon as a built-in
second axis."

### The five rules that shape every decision

1. **Only GPU/AI workloads.** The platform never tries to be a general AWS
   cost optimizer. Everything it recommends is about models, hardware,
   precision, regions, and batching for AI jobs specifically.
2. **Never guess with low confidence.** If the platform doesn't have enough
   information to make a trustworthy recommendation, it does not make one up.
   Instead it tells the customer exactly what additional information
   (a `DataRequest`) would unlock a recommendation — e.g. "install our
   telemetry agent" or "run a short calibration job."
3. **New customers start in observe-only mode.** Every new account begins in
   **shadow mode**: the platform watches, calculates what it *would* have
   recommended, and shows the customer the hypothetical savings — but it
   changes nothing. Moving to a mode where the platform can act (advisory →
   gated → autonomous) is a deliberate, logged step a human takes.
4. **We grade our own homework, in public.** Every prediction the platform
   makes ("this will cost $3.10 and produce 0.42 kg CO₂e") is later compared
   against what actually happened. The difference (the "variance") is shown to
   the customer on a dedicated page — always, not as a premium feature, not
   hidden behind a setting.
5. **Where your data lives matters.** Moving data between regions to chase a
   cheaper or greener GPU can itself cost money (data transfer/egress fees)
   and can be illegal or against policy (data residency rules, e.g. "this data
   must stay in the EU"). The platform treats egress cost as part of the bill
   it's optimizing, and treats residency rules as a hard line it will never
   cross — never just a "preference."

### End-to-end story: a workload's life

1. **Submission.** A customer (via the dashboard, the CLI `carbonctl submit`,
   the Python SDK, a GitHub Action, or an Airflow operator) submits a
   `Workload`: what model, what framework, what hardware/region they'd
   normally use (the **naive-default baseline**), their SLA (max latency, max
   cost, min accuracy), where their data lives, and any region restrictions.
   They also classify it — is this a live user-facing inference service
   (`latency_critical_inference`), a batch job (`background_inference`), a
   `training` run, a `fine_tuning` run, or an `eval_experiment`?

2. **Profiling.** The platform estimates the energy, carbon, and cost of that
   workload using the best information available, in order of preference:
   real telemetry from the customer's infrastructure, a catalog lookup for
   that exact (model, hardware) pair, an estimate based on a *similar*
   model/hardware pair, or — as a last resort — a generic hardware-wattage
   estimate. Every estimate carries a **confidence score** and a **source**
   so nothing is presented as more certain than it is.

3. **Optimization.** A background worker (never the live web request — this
   always runs asynchronously) searches across available hardware and regions
   for a combination that satisfies the customer's SLA and data-residency
   rules, and that minimizes a blend of predicted cost, predicted carbon, and
   data-transfer cost. It ranks the candidates and keeps the best plus 2–3
   runner-ups as "counterfactuals" (alternatives the customer could also
   consider).

4. **Recommendation or DataRequest.** If the best candidate's confidence is
   above the customer's threshold (0.5 by default), the platform returns a
   **Recommendation**: the chosen hardware/region/precision, predicted cost,
   predicted CO₂e, predicted latency, an explanation in plain English, and the
   savings versus the naive-default baseline the customer submitted. If
   confidence is too low, the platform returns a **DataRequest** instead —
   never a guess — explaining what would help (e.g. "we don't recognize this
   model/hardware pair; run a calibration job" or "this workload's hardware is
   unidentified; tell us what model this is").

5. **Action — gated by operational mode.** In **shadow** mode, nothing
   happens automatically; the customer just sees "if you'd used this, you'd
   have saved $X and Y kg CO₂e." In **advisory** mode, the customer can click
   "apply" themselves. In **gated** mode, recommendations within
   pre-approved policy boundaries apply automatically and anything outside
   those boundaries waits for a human. In **autonomous** mode, everything
   within policy applies automatically with just a decision log. Moving
   between these modes is always an explicit, audited action
   (`ModeChange`) — never silent, never the default for a new account.

6. **Running and reporting back.** Once the workload actually runs (on the
   customer's own infrastructure, or — for individual RunPod users — synced
   automatically from their RunPod account), the actual cost, energy, carbon,
   and latency are recorded as a `WorkloadRun`.

7. **Validation.** The platform compares what it predicted against what
   actually happened and computes the **variance** for cost, carbon, and
   latency. This shows up on the always-visible `/validation` page, broken
   down by workload class and by model, so the customer can see for themselves
   how trustworthy the platform's predictions are. If predictions are
   consistently far off (>25% sustained variance), the platform will
   automatically step the customer *back down* the automation ladder
   (e.g. autonomous → gated) — protecting the customer from acting on bad
   predictions.

8. **Policies.** Customers (mainly organizations) can write simple rules — hard
   limits ("never exceed 80g CO₂e per request") and soft preferences ("prefer
   regions with grid intensity under 200 gCO₂/kWh"). Hard limits can block a
   recommendation outright; soft preferences nudge the optimizer's ranking.

9. **Reporting.** Customers can pull summary reports for a date range,
   including a "shadow savings" report (what they would have saved had they
   been further up the automation ladder), and export audit-ready CSV/PDF/JSON
   reports.

### Individual users — the RunPod path

Not every customer is a company with an infrastructure team. Someone renting
GPUs on RunPod to run their own models is, in this platform's terms, "100%
GPU spend" — arguably the purest fit for the product. For these users:

- At signup, they choose **account type = individual** (vs. `organization`).
  This skips the team-invite flow and changes which parts of the dashboard are
  shown (no multi-user Policies page, but the Validation page always stays).
- They connect their RunPod account by pasting a **read-only** API key. The
  platform explicitly never starts, stops, or modifies their pods — it only
  reads what's running.
- A background job periodically reads their rented pods and turns each one
  into a `Workload` + `WorkloadRun` automatically — no manual submission
  needed. Free accounts sync up to 10 pods every 30 minutes; paid accounts get
  unlimited pods synced every 5 minutes.
- Because the platform usually doesn't know *what model* is running in a
  synced pod, it falls back to a **hardware-equivalence** recommendation: "a
  cheaper or greener GPU with at least the same memory and compute class would
  do the same job" — without claiming any model-specific performance numbers.
  If even that can't clear the confidence bar, the user gets a `DataRequest`
  asking them to classify the workload.
- Billing for individual accounts is handled through **Razorpay** (not
  Stripe — Stripe doesn't operate as a payment processor in India). Free-plan
  users can upgrade to Pro via a hosted Razorpay payment page from the
  Settings page; Pro unlocks the faster sync interval and unlimited pods.

---

## Part 2 — Technical architecture

### 2.1 Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI (fully async), SQLAlchemy 2.x (`Mapped[]`), Pydantic v2, Alembic, structlog, OpenTelemetry |
| Database | PostgreSQL 16 + TimescaleDB extension (hypertables for time-series tables) |
| Cache / queue | Redis (carbon-data cache, RQ job queues) |
| Object storage | S3-compatible (MinIO locally) for report exports |
| Frontend | Vite + React 18 + TypeScript (strict), TanStack Query, Tailwind, Recharts |
| SDK / CLI | Hand-written Pydantic v2 models (`sdk/python/carbon_sdk`), Typer CLI (`cli/carbonctl`) |
| Deployment (MVP) | Backend on Fly.io / ECS Fargate, frontend on Vercel |

### 2.2 High-level zones

```
Clients: React dashboard · REST API/SDK · carbonctl CLI · GitHub Action · Airflow operator
                          │ HTTPS + JWT / API key
API layer (FastAPI, app/api/v1/*) — auth, tenant routing, mode/policy checks
                          │
Services (app/services/*) — profiling, optimizer, policy, validation,
  carbon data, billing, account links, pod sync, unit economics, edge, reporting
                          │
Workers (app/workers/*, RQ on Redis) — optimizer, validation, calibration,
  policy, reporting, pod sync, attribution, edge calibration
                          │
Data: PostgreSQL + TimescaleDB · Redis · S3/MinIO
                          │
External: hardware/carbon/compute-account/billing adapters
  (NVIDIA/AMD/TPU/RunPod/edge catalogs, RunPod accounts, Razorpay, carbon data)
```

Multi-tenancy: every tenant-scoped table has a `tenant_id` FK, and a
session-scoped event listener filters every query by tenant automatically.
Cross-tenant isolation is covered by dedicated tests on every new
tenant-scoped table.

### 2.3 Operational modes

Every tenant is in exactly one mode at a time: **shadow → advisory → gated →
autonomous**. All new tenants start in `shadow`. Promotion/demotion is always
an explicit `ModeChange` row with a `user_id`, a `from_mode`/`to_mode`, and a
`triggered_by` (`user_action`, `auto_demotion_variance`, `auto_demotion_sla`).
Auto-demotion fires when sustained predicted-vs-actual variance exceeds 25%.
The current mode is always visible in the dashboard via `<ModeBanner />`, and
actions the current mode forbids are visibly disabled with an explanation
rather than hidden.

### 2.4 Data model

All tables: `id` (UUID PK), `tenant_id` (UUID FK) where tenant-scoped,
`created_at`, `updated_at`.

**Tenancy & access**
- `Tenant` — name, `plan` (free/pro/enterprise), `account_type`
  (organization/individual), `operational_mode`, `confidence_threshold`,
  settings JSONB.
- `User` — tenant-scoped account, `role` (admin/engineer/esg_viewer).
- `ApiKey` — programmatic access, hashed key.
- `Invite` — org invitations.
- `WaitlistEntry` — pre-signup landing-page waitlist.

**Workloads & profiling**
- `Workload` — the submitted job: class, `model_id` (FK to `models`,
  defaulting to a sentinel `unidentified-workload` row when unknown),
  framework, status, `submitted_config` (the naive-default baseline config),
  `sla`, `data_location`, `data_size_gb`, `allowed_regions`, `metadata`
  (incl. `external_ref`/`source` for pod-synced workloads), and an indexed
  `external_ref` column used as the RunPod-pod upsert key.
- `WorkloadProfile` — estimated energy/CO₂e/cost/egress, `confidence`,
  `source` (`telemetry` | `model_estimate` | `similarity_estimate` |
  `fallback` | `calibration` | `hardware_equivalence`), optional
  `similarity_neighbor_id`.
- `WorkloadRun` — **hypertable** on `(started_at, tenant_id)`. Actual
  energy/CO₂e/cost/egress/latency, hardware/region actually used.

**Catalog**
- `Model` (`AIModel` class) — name, family, architecture, parameter count,
  framework, default precision. Includes the sentinel
  `unidentified-workload` row (excluded from `/catalog/models` results).
- `Hardware` — vendor, model, TDP, FLOPS (fp16/int8), memory, `flops_class`.
- `EfficiencyProfile` — `(model, hardware, precision)` throughput/utilization/
  flops-per-watt, `confidence_floor`, `source` (`public_benchmark` |
  `vendor_datasheet` | `calibration` | `federated` | ...).
- `CalibrationJob` — async job to measure a real `(model, hardware)` pair.

**Carbon**
- `Region` — code, name, country, `grid_zone`, lat/long,
  `avg_gco2_per_kwh`, `egress_cost_per_gb` (JSONB map; missing pairs fall back
  to a default $/GB constant).
- `CarbonIntensitySample` — **hypertable** on `(timestamp, region_id)`,
  average/marginal gCO₂/kWh per region over time.

**Optimization, validation, policy**
- `Recommendation` — ranked `(hardware, region, time, precision)` config,
  predicted cost/CO₂e/egress/latency, `confidence`, `explanation`,
  `naive_default_baseline`, `counterfactual_alternatives`, and
  `config["profile_source"]` (e.g. `hardware_equivalence`).
- `DataRequest` — `reason`, `suggested_action`, `blocking_recommendation`.
- `ValidationRecord` — **hypertable** on `(recorded_at, tenant_id)`,
  per-run variance for CO₂e/cost/latency.
- `Policy` — declarative hard-limit/soft-preference rules JSONB,
  `enforcement_mode`, optional `workload_class_scope`.
- `PolicyEvaluation` — pass/soft_violation/hard_violation per workload+policy.
- `ModeChange` — audited mode transitions (see §2.3).

**Individual accounts / external integrations**
- `ExternalAccountLink` — tenant's connection to a compute provider
  (`provider`, `external_account_id`, Fernet-`encrypted_credential`,
  `status`, `last_synced_at`, `last_sync_error`). Unique per
  `(tenant_id, provider)`.
- `Subscription` — Razorpay subscription (`razorpay_customer_id`,
  `razorpay_subscription_id`, `plan`, `status`, `current_period_end`).
  Unique per `tenant_id`.

**Edge (Feature 5)**
- `EdgeNode` — a registered edge device (capacity, location).
- `EdgeHeartbeat` — **hypertable**, periodic capacity/load telemetry.
- `EdgeWorkloadAssignment` — which workload is scheduled on which edge node.

**Unit economics (Feature 4)**
- `BusinessMetric` — a tenant-defined outcome unit (e.g. "requests served",
  "documents processed").
- `OutcomeEvent` — **hypertable**, a metric value tied to a `WorkloadRun`.
- `CostAttribution` — period-aggregated cost/CO₂e per outcome unit.

**Reporting & audit**
- `ReportExport` — async CSV/PDF/JSON export job.
- `AuditLog` — **hypertable** on `(created_at, tenant_id)`, immutable record
  of every sensitive action (`mode.promoted`, `policy.created`,
  `integration.connected`, `billing.subscription_activated`, etc.).

Hypertables: `WorkloadRun`, `ValidationRecord`, `CarbonIntensitySample`,
`AuditLog`, `EdgeHeartbeat`, `OutcomeEvent` — all created via raw
`op.execute("SELECT create_hypertable(...)")` in Alembic migrations.

Current schema state: migrations `0001`–`0011`, latest
`0011_razorpay_billing.py`.

### 2.5 Services (`backend/app/services/`)

**Profiling & catalog**
- `workload_service.py` — submission, lifecycle, orchestrates profiling and
  DataRequest issuance.
- `profiler.py` — the four-tier estimation chain (telemetry → catalog →
  similarity → fallback), each tier carrying its own confidence range.
- `similarity.py` — nearest-neighbor matching by architecture family,
  parameter-count log-distance, precision, and `flops_class`; exposes
  `FLOPS_CLASS_RANK` and handles the zero-parameter sentinel model safely.
- `calibration_service.py` — turns aggregated `WorkloadRun` actuals into a new
  `EfficiencyProfile` with `source="calibration"`; confidence scales
  0.55 → 0.85 as more runs accumulate (3/5/10/20).
- `classifier.py` — maps `WorkloadClass` to the optimizer's allowed
  temporal/region/hardware flexibility per §5.2.

**Optimizer (`app/services/optimizer/`)**
- `engine.py` — `run_optimization`: checks whether the workload's model is the
  `unidentified-workload` sentinel and routes either to the normal
  efficiency-profile path or the hardware-equivalence path; persists the
  resulting `Recommendation` or `DataRequest`.
- `scoring.py` — the weighted objective: predicted cost, CO₂e, egress cost,
  and a locality penalty, subject to SLA and `allowed_regions` constraints.
- `confidence.py` — suppression logic: below threshold →
  `DataRequest` (`optimizer_confidence_too_low` / `no_model_identified`
  reasons, `run_calibration` / `classify_workload` suggested actions).
- `equivalence.py` — `score_equivalent_hardware`: for unidentified workloads,
  ranks candidate hardware by `flops_class`/memory tier vs. the workload's
  current hardware, with confidence constants `CONFIDENCE_CLOSE_MATCH=0.6`,
  `CONFIDENCE_SUBSTITUTE=0.35`, `CONFIDENCE_NO_CURRENT_HARDWARE=0.3`.
- `locality.py` — egress-cost computation (`compute_egress_cost`, with a
  `_DEFAULT_EGRESS_COST_PER_GB` fallback for region pairs without an explicit
  rate) and `allowed_regions` enforcement.
- `solvers/brute_force.py` — enumerates `(hardware, region)` candidates,
  scores each (via `EfficiencyProfile` or, for sentinel models, via
  hardware-equivalence), and ranks them. Pre-computes an
  `EfficiencyProfile` cache to avoid N+1 queries. `CandidateSolution` carries
  `profile_source` (`efficiency_profile` | `hardware_equivalence`).

**Policy (`app/services/policy/`)**
- `dsl.py` — parses the JSONB policy DSL (hard limits + soft preferences).
- `evaluator.py` — pure evaluation function, no DB/I/O.
- `engine.py` — CRUD + ties evaluation into the optimizer/post-run pipeline.

**Routing (Feature 2 — `app/services/routing/`)**
- `intent_scorer.py` — scores a workload's complexity (0.0 simple → 1.0
  complex) from its submitted characteristics.
- `tier_config.py` — defines model tiers (e.g. foundation / mid-tier /
  specialized) and routing thresholds.
- `model_router.py` — routes a workload to a model tier based on intent score
  and SLA, surfaced via `POST /workloads/{id}/route` and the frontend's
  "routing decision panel."

**Carbon & validation**
- `carbon_service.py` — fetches region carbon intensity via the carbon
  adapter, caches in Redis with a 5-minute TTL.
- `validation_service.py` — computes and persists per-run variance
  (cost/CO₂e/latency), feeds the `/validation` page and auto-demotion logic.
- `reporting_service.py` — summary metrics, shadow-savings report, export job
  management.

**Individual accounts / billing**
- `account_link_service.py` — `connect_runpod` (validate → encrypt → store →
  audit → enqueue sync), `get_runpod_link`, `revoke_runpod`, `trigger_sync`
  (enqueue-only).
- `pod_sync_service.py` — `sync_tenant_pods`: reads a tenant's RunPod pods,
  upserts `Workload`/`WorkloadRun` rows keyed on `external_ref`, applies the
  image-name classification heuristic, enforces the free-tier 10-pod cap,
  writes `AuditLog("integration.sync_failed")` on adapter errors.
- `billing_service.py` — `get_subscription`, `create_checkout_session`,
  `cancel_subscription`, `handle_webhook_event` for all Razorpay
  subscription-lifecycle events.
- `email_service.py` — async email dispatch for invites/notifications.

**Edge & unit economics**
- `unit_economics_service.py` — maps workload cost/CO₂e to a tenant's
  `BusinessMetric` outcome units and aggregates `CostAttribution`.
- Edge-node registration/heartbeat/assignment logic backing
  `app/api/v1/edge.py`.

**Access/admin**
- `mode_service.py` — promotion/demotion (including auto-demotion on
  variance/SLA breach).
- `invite_service.py`, `waitlist_service.py` — org invitations and landing-page
  waitlist management.

### 2.6 API surface (`backend/app/api/v1/`)

Base path `/api/v1`. Auth via JWT (`Authorization: Bearer`) or `X-API-Key`.
Errors are RFC 7807 `application/problem+json` with `type`/`title`/`status`/
`detail`/`code`.

| Router | Representative endpoints |
|---|---|
| `auth.py` | `POST /register` (incl. `account_type`), `POST /login`, `POST /refresh`, `POST/DELETE /api-keys` |
| `workloads.py` | `POST /workloads`, `GET /workloads`, `GET /workloads/{id}`, `GET /workloads/{id}/profile`, `GET /workloads/{id}/recommendation`, `POST /workloads/{id}/recommendation/apply`, `POST /workloads/{id}/runs`, `POST /workloads/{id}/route`, `DELETE /workloads/{id}` |
| `validation.py` | `GET /validation/summary`, `/by-class`, `/by-model`, `/histogram` |
| `policies.py` | `GET/POST /policies`, `PUT/DELETE /policies/{id}`, `POST /policies/{id}/dry-run` |
| `catalog.py` | `GET /catalog/models` (sentinel filtered out), `/hardware`, `/profiles`, `POST /calibration-jobs`, `GET /calibration-jobs/{id}` |
| `carbon.py` | `GET /carbon/intensity`, `/carbon/regions` |
| `reporting.py` | `GET /reports/summary`, `/reports/shadow-savings`, `POST /reports/export`, `GET /reports/exports/{id}` |
| `mode.py` | `GET /tenants/me`, `GET/POST /tenants/me/mode`, `GET /tenants/me/mode-changes` |
| `integrations.py` | `POST /integrations/runpod/connect`, `GET /integrations/runpod`, `POST /integrations/runpod/sync`, `DELETE /integrations/runpod` |
| `billing.py` | `POST /billing/checkout-session`, `POST /billing/cancel-subscription`, `GET /billing/subscription`, `POST /billing/webhook` (public, Razorpay-signed) |
| `edge.py` | `POST /edge/nodes/register`, `POST /edge/nodes/{id}/heartbeat`, `GET /edge/nodes`, `GET /edge/nodes/{id}`, `DELETE /edge/nodes/{id}`, `GET /edge/assignments` |
| `unit_economics.py` | `POST/GET /unit-economics/metrics`, `POST /unit-economics/events`, `GET /unit-economics/attribution`, `/attribution/trend` |
| `admin.py` | invites, user/tenant management, `GET /admin/system`, `GET /admin/audit`, waitlist management |
| `waitlist.py` | `POST /waitlist` (public) |
| `sse.py` | `GET /sse/carbon` (server-sent events for live carbon intensity) |

**Recommendation vs. DataRequest contract** — a workload's
`/recommendation` endpoint returns one of two shapes:

```json
{ "type": "recommendation", "config": {...}, "predicted_co2e_kg": 0.42,
  "predicted_cost_usd": 3.10, "confidence": 0.82,
  "naive_default_baseline": {...}, "counterfactual_alternatives": [...] }
```
```json
{ "type": "data_request", "reason": "no_catalog_match",
  "suggested_action": "run_calibration", "blocking_recommendation": true }
```

### 2.7 Adapters (`backend/app/adapters/`)

All external calls go through an adapter with a circuit breaker (opens after
3 consecutive failures for 60s) and a timeout — never a bare HTTP call in
service code.

- **`hardware/`** — `HardwareAdapter` ABC + `nvidia.py`, `amd.py`, `tpu.py`,
  `edge.py`, `runpod.py` (live GraphQL pricing/availability, 5-min Redis
  cache), and `registry.py` (vendor registry, this is **Feature 1 —
  Cross-Hardware Abstraction**). RunPod's adapter also exposes
  `region_code_for_datacenter()`, reused by the compute-account adapter.
- **`compute_accounts/`** — `ComputeAccountAdapter` ABC + `runpod.py`
  (read-only `myself { pods }` GraphQL; `validate_credential` returns the
  account id used to populate `ExternalAccountLink.external_account_id`).
- **`billing/`** — `BillingAdapter` ABC + `razorpay.py` (REST API via
  `httpx.AsyncClient` + Basic auth, HMAC-SHA256 webhook signature
  verification via `hmac.compare_digest`).
- **`carbon/`** — carbon-intensity adapter ABC + a static-data implementation
  (per-region `avg_gco2_per_kwh`).

Credentials are encrypted at rest via Fernet (`app/core/security.py`
`encrypt_credential`/`decrypt_credential`, keyed by
`Settings.external_credential_key`) and redacted from logs by a structlog
processor (`_redact_sensitive_keys` in `app/core/observability.py`) covering
`credential`/`encrypted_credential`/`api_key`.

### 2.8 Workers & scheduled jobs (`backend/app/workers/`, `app/jobs/`)

All workers are RQ consumers on Redis and must be idempotent (re-processing
the same message produces the same result).

| Worker / job | Queue | Triggered by |
|---|---|---|
| `optimizer_worker.py` | `optimizer` | New/updated workload — **never run synchronously from a request handler** |
| `validation_worker.py` | `validation` | Workload run completion |
| `calibration_worker.py` | `calibration` | `CalibrationJob` creation |
| `policy_worker.py` | `policy` | Post-run policy evaluation |
| `reporting_worker.py` | `reporting` | Report export request |
| `attribution_worker.py` | `attribution` | Periodic unit-economics aggregation |
| `pod_sync_worker.py` + `app/jobs/pod_sync.py` | `pod_sync` | APScheduler interval job (every 5 min, checks which tenants are due based on `plan`) |
| edge calibration worker | `edge_calibration` | Edge-node heartbeat/assignment cycle |

### 2.9 Frontend (`frontend/src/`)

Routes (`src/routes/`):

- **Overview / dashboard** — top-level summary, `<ModeBanner />` always
  visible.
- **Workloads** — list, detail (profile, recommendation/DataRequest,
  routing-decision panel), submission.
- **Validation** (`/validation`) — mandatory, unflagged: 30-day variance
  histogram, by-class and by-model variance tables, methodology link.
- **Policies** (`/policies`) — YAML editor + dry-run; hidden from nav for
  `account_type=individual` tenants.
- **Reports** — KPIs, charts, export polling.
- **Green Compute** (Feature 3) — live carbon-intensity map, workload carbon
  table, savings ticker, SSE-driven.
- **Unit Economics** (Feature 4) — business-metric definitions, outcome
  events, cost-attribution + trend views.
- **Edge** (Feature 5) — edge-node registration, heartbeat status, workload
  assignments.
- **Admin** — tenant/user/invite/waitlist management, audit log, system
  health (admin role only).
- **Onboarding** (`/onboarding/connect-runpod`) — for `account_type=individual`
  signups: RunPod API-key connect form (read-only scope explained) or "skip
  for now," both leading to `/workloads`.
- **Settings** — mode promotion (confirmation modal), API keys, "Connected
  accounts" (RunPod status/sync/disconnect), and "Billing" (individual tenants
  only — plan, upgrade/cancel via Razorpay).

Conventions: TanStack Query for all server state (`['workloads', id]`-style
keys), Tailwind with `dark:` variants, react-hook-form + zod for forms,
Recharts for charts, MSW for API mocking in tests, Playwright for E2E.

> Known deviation: `src/types/api.ts` is currently **hand-maintained**, not
> generated via `pnpm gen:api` — `openapi-typescript` v7's output format
> doesn't match the hand-written named-interface style used across ~30
> frontend files. Treat `api.ts` as source of truth until this is resolved.

### 2.10 SDK, CLI, and integrations

- **Python SDK** (`sdk/python/carbon_sdk/`) — `CarbonClient` wraps the REST
  API: `submit_workload`, `get_workload`, `get_recommendation`, `report_run`,
  `shadow_savings_report`, `list_models`/`list_hardware`, plus
  `connect_runpod`/`get_runpod_link`/`sync_runpod`/`revoke_runpod` and
  `get_subscription`/`create_checkout_session`/`cancel_subscription`.
- **CLI** (`cli/carbonctl/`) — Typer app: `submit`, `status`, `shadow-report`,
  `report`, `connect runpod`, `connect status`, `pods sync`. Config resolved
  from env vars, `~/.carbonctl/config.toml`, or flags; rich-table output.
- **GitHub Action** (`integrations/github-action/`) — composite action;
  inputs `workload_file`/`carbon_threshold_gco2e`/`api_key`/`base_url`;
  fails the check if predicted CO₂e exceeds the threshold (a `DataRequest`
  always passes — principle #2).
- **Airflow provider** (`integrations/airflow-provider/`) —
  `CarbonAwareOperator(on_exceed="fail"|"skip"|"warn")`, polls the
  recommendation endpoint with 404 retry, `DataRequest` always passes.

### 2.11 Observability

structlog everywhere (no `print`/stdlib `logging`), every log line carries
`tenant_id` and `request_id`. OpenTelemetry tracing across API → service →
worker. Sensitive fields (credentials, API keys) are redacted by a dedicated
structlog processor before they ever reach a sink.

### 2.12 Deployment

| Environment | Backend | Frontend | DB | Queue |
|---|---|---|---|---|
| MVP | Fly.io / ECS Fargate (Docker) | Vercel | Managed Postgres + Timescale | Redis (RQ) |
| Production | ECS/Kubernetes | Vercel/CloudFront | RDS Postgres + Timescale + replica | SQS/Kafka |

---

## Part 3 — Stakes Features (post-MVP, all shipped)

1. **Cross-Hardware Abstraction** — a vendor-agnostic `HardwareAdapter`
   registry (NVIDIA, AMD, TPU, edge, RunPod) with shared `flops_class`/memory
   comparisons, the foundation the hardware-equivalence path (§2.5) builds on.
2. **Intent-Aware Request Routing** — scores a workload's complexity and
   routes it to an appropriate model tier (foundation/mid-tier/specialized)
   against its SLA; surfaced as a "routing decision panel" on the workload
   detail page.
3. **Green Compute Dashboard** — a live view of carbon intensity, per-workload
   carbon, and a running savings ticker, updated via server-sent events.
4. **Automated Unit Economics Attribution** — lets a tenant define business
   outcome metrics (e.g. "documents processed") and automatically attributes
   workload cost/CO₂e to those outcomes, with trend views.
5. **Edge-to-Cloud Orchestration** — registers edge nodes, tracks their
   capacity/load via heartbeats, and assigns workloads between edge and cloud.

---

## Part 4 — Individual-user / RunPod expansion (steps 16–22)

Covered in detail in `docs/individualuser.md` (§IND-1 through §IND-14). Summary
of what changed vs. the organization-only MVP:

- New `account_type` axis on `Tenant` (`organization`/`individual`),
  independent of `plan` (`free`/`pro`/`enterprise`).
- New `ExternalAccountLink` and `Subscription` tables, both tenant-scoped and
  cross-tenant-isolation-tested.
- A sentinel `unidentified-workload` model row routes pod-synced (and any
  other unclassified) workloads to the **hardware-equivalence** recommendation
  path instead of the normal `EfficiencyProfile` lookup.
- RunPod hardware adapter (public pricing/availability) + RunPod compute
  account adapter (per-tenant, read-only pod listing) + RunPod region/carbon
  mapping (13 new `Region` rows with real `avg_gco2_per_kwh`).
- Pod sync service/worker: turns a tenant's RunPod pods into
  `Workload`/`WorkloadRun` rows automatically, idempotently, with a free-tier
  cap of 10 pods.
- Razorpay billing (chosen over Stripe for India payment-processor support):
  checkout via hosted payment page (`short_url`), webhook-driven subscription
  lifecycle, cancellation via direct API call (no customer portal).
- Frontend: account-type-aware signup, onboarding flow
  (`/onboarding/connect-runpod`), Settings sections for connected accounts and
  billing, nav hides `/policies` for individual tenants (never `/validation`).

### Known deferred follow-ups

- **"Deploy this config on RunPod" deep link** (§IND-11) — not built; needs a
  verified RunPod console deep-link URL/param shape.
- **Full RunPod egress-cost matrix** — the 13 new RunPod regions have empty
  `egress_cost_per_gb`, falling back to the default $0.09/GB rather than
  fabricated per-pair pricing.
- **Razorpay subscription renewal beyond 10 years** (`total_count=120`
  monthly cycles) — renewing past that requires creating a new subscription;
  not yet automated.
- **Image-based workload classification** in pod sync is a static table only;
  RunPod's `myself.pods` query doesn't expose the container image yet, so this
  heuristic is partially limited.
- **`pnpm gen:api`** is not currently usable against the hand-maintained
  `api.ts` format (see §2.9) — either reconfigure `openapi-typescript` for
  named-type output, or formally drop `gen:api` from the docs.

---

## Part 5 — Where to go next

- New build steps: read `docs/PROGRESS.md` for current status, then the
  relevant `DESIGN.*.md` slice per `docs/DESIGN.index.md`.
- Policy authoring: `docs/POLICY_DSL.md`.
- Validation/variance methodology: `docs/METHODOLOGY.md`.
- Architecture decisions: `docs/DECISIONS.md`.
- Known bugs: `docs/BUGS.md`.
