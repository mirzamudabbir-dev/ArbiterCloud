# DESIGN.md — Section Index

> **Never read `DESIGN.md` directly.** Load only the slice file(s) listed for your current step.
> All slice files live in `docs/`. DESIGN.md is the canonical source; slices are authoritative excerpts.

---

## Slice map

| File | Covers | Load for steps |
|------|--------|----------------|
| `DESIGN.arch.md` | §1 Principles · §2 Overview · §3 Modes · §4 Architecture (zones + service breakdown + deployment) | 1, 3, any arch decision |
| `DESIGN.services.md` | §5 Components — Profiler (5.1) · Classifier (5.2) · Catalog (5.3) · Carbon (5.4) · Optimizer (5.5) · Validation (5.6) · Policy (5.7) · Dashboard (5.8) · Integrations (5.9) | 4, 5, 6, 7, 8, 9, 12, 13, 14 |
| `DESIGN.data.md` | §8 Data models (all ORM classes + indexes) | 2, any schema/migration work |
| `DESIGN.api.md` | §7 API endpoints (all routes + contracts) | 3, 6, 7, 8, 9, 10, 12, 13 |
| `DESIGN.ops.md` | §6 Observability (logging, tracing, metrics, alerting) | 11 |
| `DESIGN.structure.md` | §9 Folder structure (authoritative repo tree) | 1, any "where does this file go" question |

---

## Five principles (memorize — never re-read for these)

1. GPU workloads only — no general cloud/EC2/K8s optimization.
2. No low-confidence recommendations — return `DataRequest` instead.
3. Tenants start in `shadow`; promotion is explicit and audited.
4. Predicted-vs-actual variance is always visible to the customer.
5. Data locality (egress cost + residency) is in the objective function.

---

## Domain vocabulary (memorize)

`Workload` · `WorkloadClass` · `Profile` · `Recommendation` · `DataRequest` · `naive-default baseline` · `operational mode` (shadow/advisory/gated/autonomous) · `ModeChange` · `Variance`

---

## Key numbers

- Confidence threshold default: **0.5** (tenant-configurable)
- Shadow default onboarding period: **30 days**
- Profile aging: **6 months** → confidence degraded
- Auto-demotion trigger: **>25% sustained variance**
- Variance goal: **<15%** within 90 days

---

## Cross-step dependencies (load both slices when crossing these)

- Step 3 (auth/mode) → needs `DESIGN.arch.md` (§3) + `DESIGN.api.md` (§7 auth/mode routes)
- Step 6 (workload service) → needs `DESIGN.services.md` (§5.1–5.2) + `DESIGN.api.md` (§7 workloads)
- Step 7 (optimizer) → needs `DESIGN.services.md` (§5.3–5.5) + `DESIGN.data.md` (Recommendation/DataRequest models)
- Step 9 (validation) → needs `DESIGN.services.md` (§5.6) + `DESIGN.data.md` (ValidationRecord) + `DESIGN.api.md` (§7 validation routes)
- Step 12-C (settings UI) → needs `DESIGN.arch.md` (§3 mode text) + `DESIGN.api.md` (§7 mode routes)
- Step 15 (E2E) → needs `DESIGN.arch.md` + `DESIGN.services.md`
