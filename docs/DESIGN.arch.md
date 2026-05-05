# DESIGN — Architecture slice (§1 · §2 · §3 · §4)

> Authoritative excerpt from `DESIGN.md`. Do not read `DESIGN.md` directly.

---

## §1 Design Principles (non-negotiable)

1. **GPU workloads, not general cloud spend.** We are AI-native FinOps. We do not compete on EC2 rightsizing or RDS optimization. Our optimizer understands models, precision, batching, and accelerator utilization — that is our moat.
2. **No low-confidence recommendations.** Below a confidence threshold we suppress the recommendation and ask the customer for better telemetry. A wrong recommendation costs more trust than a missing one.
3. **Customers earn their way up the automation ladder.** Every tenant starts in shadow mode. Promotion to advisory, gated, and autonomous is an explicit, audited action — never a default.
4. **Predicted savings are validated against actuals, transparently.** Every prediction is matched to its outcome. The variance is exposed to the customer in the dashboard. Hiding the gap destroys the trust that makes the product valuable.
5. **Data locality is a first-class objective.** Egress costs and data residency are part of the optimizer's objective function from day one, not retrofitted later.

---

## §2 Overview

**Purpose:** Multi-tenant SaaS that measures, simulates, optimizes, and (optionally) enforces energy and carbon decisions for AI workloads. A **decision-intelligence control plane** between observability tools and execution infrastructure — not a reporting dashboard.

**Positioning:** FinOps-first for GPU workloads, with carbon as a built-in second axis. Cost is the hook; carbon is the wedge into multi-year ESG-budget renewals.

**Core value:** Given an AI workload, recommend or automatically select the optimal `(hardware, region, time, model_variant)` minimizing GPU cost and CO₂e while satisfying latency, accuracy, budget, and data-locality constraints.

**Measurable goals:**
- ≥ 30% GPU cost reduction vs. naive-default baseline
- ≥ 20% CO₂e reduction per workload vs. naive-default baseline
- 100% SLA compliance on latency, accuracy, cost, and data-locality
- Predicted-vs-actual variance < 15% within 90 days of onboarding
- Explainable decisions (reasoning + counterfactual on every recommendation)
- Audit-ready ESG reports (CDP, TCFD, EU CSRD aligned)

**Baseline methodology:** "Reduction" is measured against the **naive-default baseline**: the configuration the customer's existing scheduler / cloud default would have selected without intervention. Computed at submission time and stored alongside the recommendation. Provable, auditable, defensible — not counterfactual modeling.

**Users:**

| Role | Primary use |
|------|-------------|
| ML platform engineer | Integrate via SDK/CI, configure SLAs |
| Infra/DevOps | Connect telemetry sources, manage policies |
| FinOps lead | Own the cost-savings narrative, primary buyer |
| ESG / Sustainability officer | Consume reports, set carbon budgets, renewal driver |

**Non-goals (MVP):** Real-time sub-second inference routing · Cross-cloud automated migration · Custom hardware procurement · Carbon offsets/RECs · General cloud cost optimization (out of scope by principle #1).

---

## §3 Operational Modes

Every tenant operates in exactly one mode at any time. Mode is set per-policy or globally; promotion is logged in the audit trail.

| Mode | What the platform does | Customer sees | Default for |
|------|------------------------|---------------|-------------|
| **Shadow** | Observes workloads, generates recommendations, **takes no action**, logs hypothetical savings | "If you had used us, you would have saved $X and Y kg CO₂e" | All new tenants, first 30 days |
| **Advisory** | Surfaces recommendations; user manually applies via UI/API/CI | Inbox of pending recommendations with one-click apply | Most paid customers |
| **Gated** | Auto-applies recommendations within pre-approved policy classes; flags out-of-policy for human approval | Approval queue + automated decisions log | Mature deployments |
| **Autonomous** | Fully automated within policy guardrails | Decision log only; alerts on anomalies | Rare, high-trust deployments |

**Promotion ladder:** shadow → advisory → gated → autonomous. Demotion can happen automatically if predicted-vs-actual variance exceeds threshold or SLA violations occur. Promotion is a first-class audited action requiring admin role.

**Why shadow is the default:** 30-day shadow trial produces a concrete dollar number before any configuration risk is taken. This is how POCs close.

---

## §4 Architecture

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
│  ┌──────────┐ ┌─────────┐ ┌────────────┐ ┌──────────────┐  │
│  │ Workload │ │ Catalog │ │ Optimizer  │ │ Policy engine│  │
│  └──────────┘ └─────────┘ └────────────┘ └──────────────┘  │
│  ┌──────────────────────┐ ┌─────────────────────────────┐  │
│  │ Carbon Data Service  │ │ Validation Service          │  │
│  │ (cached + adapter)   │ │ (predicted-vs-actual)       │  │
│  └──────────────────────┘ └─────────────────────────────┘  │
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
| TimescaleDB extension | Time-series — carbon intensity samples, workload telemetry, validation actuals | From day one |
| Redis | Carbon-data cache, job queue, rate limit counters, session state | All environments |
| S3 (or compatible) | Generated reports, large export artifacts, calibration job outputs | All environments |

**Why TimescaleDB from day one:** Carbon-intensity samples alone — 5-min granularity × 50 regions = ~5M rows/year. Add per-workload telemetry across 100 customers → billions within 18 months. TimescaleDB hypertables on `(time, tenant_id, region)` keep this performant without a separate ClickHouse stack.

### Deployment

| Environment | Backend | Frontend | DB | Queue |
|-------------|---------|----------|-----|-------|
| MVP | Fly.io or small ECS (Docker) | Vercel | Managed Postgres + Timescale | Redis (RQ or Celery) |
| Production | ECS / Kubernetes | Vercel / CloudFront | RDS Postgres + Timescale + read replica | SQS or Kafka |

Multi-tenancy: shared schema with `tenant_id` FK on every table; row-level isolation enforced at the ORM layer.
