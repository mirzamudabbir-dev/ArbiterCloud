# DESIGN — Folder structure slice (§9)

> Authoritative excerpt from `DESIGN.md`. Do not read `DESIGN.md` directly.
> This is the **authoritative repo tree**. Do not add files outside this structure without explicit approval.

---

## §9 Folder Structure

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
│   │   │   ├── validation_service.py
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
│   │   │   ├── validation_worker.py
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
│   │   ├── models.json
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
│   ├── DESIGN.md                    # canonical source of truth
│   ├── DESIGN.index.md              # section map — load this at session start
│   ├── DESIGN.arch.md               # §1 §2 §3 §4 — load for steps 1, 3
│   ├── DESIGN.services.md           # §5 — load for steps 4–9, 12–14
│   ├── DESIGN.data.md               # §8 — load for step 2, schema work
│   ├── DESIGN.api.md                # §7 — load for steps 3, 6–10, 12–13
│   ├── DESIGN.ops.md                # §6 — load for step 11
│   ├── DESIGN.structure.md          # §9 — load for step 1, file placement questions
│   ├── PRINCIPLES.md
│   ├── PROGRESS.md
│   ├── API.md                       # OpenAPI-generated
│   ├── POLICY_DSL.md
│   ├── METHODOLOGY.md
│   └── DEPLOYMENT.md
│
└── README.md
```
