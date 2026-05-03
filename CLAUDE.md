# Project: AI Carbon Optimization Platform

A multi-tenant SaaS that measures, simulates, optimizes, and (optionally) enforces energy and carbon decisions for AI workloads. **FinOps-first for GPU workloads, with carbon as a built-in second axis.** Cost is the hook; carbon is the wedge.

The full design lives in `@docs/DESIGN.md`. Read it before any non-trivial change.

---

## Five design principles (non-negotiable)

1. **GPU workloads, not general cloud spend.** No EC2 rightsizing, no general FinOps. We optimize models, precision, batching, accelerators.
2. **No low-confidence recommendations.** Below the confidence threshold, return a `DataRequest`, never a `Recommendation`.
3. **Customers earn their way up the automation ladder.** Every tenant starts in shadow mode. Mode promotion is explicit and audited.
4. **Predicted savings are validated against actuals, transparently.** Variance is exposed in the UI by default. Never gate it behind a flag.
5. **Data locality is a first-class objective.** Egress cost is in the objective function. Residency is a hard constraint.

Every PR, prompt, and design choice must be checkable against these. If a request violates one, push back.

---

## Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.x (typed `Mapped[]`), Pydantic v2, Alembic, structlog, OpenTelemetry, pytest, ruff, mypy.
- **Data:** PostgreSQL 16 with TimescaleDB extension. Redis for cache + queue. S3 (minio locally) for artifacts.
- **Frontend:** Vite + React 18 + TypeScript (strict), TanStack Query, Tailwind, Recharts. Types generated from OpenAPI.
- **Workers:** RQ or Celery on Redis at MVP; SQS/Kafka in production.
- **Deployment (MVP):** Fly.io or ECS Fargate for backend, Vercel for frontend. Not Render.

---

## Repository layout

Authoritative tree in `@docs/DESIGN.md` section 9. Top-level: `backend/`, `frontend/`, `sdk/`, `cli/`, `agent/`, `integrations/`, `infra/`, `docs/`.

Path-scoped `CLAUDE.md` files exist in `backend/` and `frontend/` with stack-specific rules. They load only when working in those directories.

---

## Always do

- **Read `@docs/PROGRESS.md` first** to know what phase the build is in.
- **Tests before implementation.** Write the failing test, run it, then implement. No exceptions.
- **Run the full local check before saying "done":** `pytest`, `ruff check`, `mypy`, `tsc --noEmit`, frontend `vitest`.
- **Use plan mode for multi-file changes, schema changes, migrations, or anything touching the optimizer.** Add `ultrathink` for architecture decisions.
- **Reference `@docs/DESIGN.md` sections by number** — don't paste them. The doc is the source of truth.
- **Update `@docs/PROGRESS.md`** at the end of every session.
- **Keep functions small and named after what they do.** No `process()`, `handle()`, `manage()` — be specific.
- **Type everything.** No `Any` in Python, no `any` in TypeScript. If you need to escape, use `# type: ignore[reason]` with a real reason or a `// @ts-expect-error` with explanation.
- **`tenant_id` on every multi-tenant table and every query.** Cross-tenant leaks are the single worst bug class.
- **Every `Recommendation` row carries its `naive_default_baseline`.** This is how savings are computed. Treat it as a required field.
- **Every prediction we make gets a `confidence` score and a `source`.** Never produce numbers without provenance.

---

## Never do

- Do not produce a `Recommendation` with confidence below the tenant threshold. Return a `DataRequest`.
- Do not implement features outside the GPU-workload scope (general cloud cost, K8s rightsizing, web-app perf). Push back on the user if asked.
- Do not start tenants in any mode other than `shadow`. Promotion requires an explicit `ModeChange` with a user_id and reason.
- Do not hide the validation/variance UI behind a flag, beta gate, or paid tier. It ships visible.
- Do not add `Any`/`any` types to silence the type-checker.
- Do not run synchronous calls into the optimizer from API request handlers. Always go through the queue.
- Do not modify migration files after they've been applied to any environment. Add a new migration.
- Do not add files outside the structure in `@docs/DESIGN.md` section 9 without explicit approval.
- Do not bring in heavy dependencies (numpy, pandas, scipy in the request path) without justification. The optimizer is allowed to use them; the API layer is not.
- Do not write production code without a corresponding test in the same PR.

---

## Conventions

- **Commits:** Conventional Commits (`feat:`, `fix:`, `chore:`, `refactor:`, `test:`, `docs:`). Subject under 72 chars. Body explains why.
- **Branch names:** `phase-N-brief-description` during MVP build, then `feat/...`, `fix/...` after.
- **Python files:** snake_case. Classes PascalCase. Module-level constants UPPER_SNAKE.
- **TypeScript files:** components `PascalCase.tsx`, hooks `useCamelCase.ts`, utilities `camelCase.ts`.
- **Imports:** absolute from project root in both Python (`backend.app.services...`) and TS (`@/components/...`).
- **Errors:** raise specific exceptions from `app/core/exceptions.py`. Don't catch broad `Exception` except at the API boundary.
- **Logging:** structlog only. No `print`, no stdlib `logging`. Always include `tenant_id` and `request_id` context.
- **API errors:** return RFC 7807 problem+json with `type`, `title`, `status`, `detail`, `code`.

---

## Domain vocabulary (use these terms exactly)

- **Workload** — a unit of AI work submitted by a customer. Has a class, an SLA, and source data location.
- **Workload class** — `latency_critical_inference`, `background_inference`, `training`, `fine_tuning`, `eval_experiment`. Never invent new classes without updating the schema and the design doc.
- **Profile** — the energy/cost/carbon estimate for a workload, with confidence and source.
- **Recommendation** — the optimizer's output: a chosen `(hardware, region, time, precision)` tuple with predicted metrics.
- **DataRequest** — what we return instead of a Recommendation when confidence is too low. Includes a `suggested_action`.
- **Naive-default baseline** — the configuration the customer originally submitted. Savings are measured against it.
- **Operational mode** — `shadow` | `advisory` | `gated` | `autonomous`. Tenant-level, with policy-class overrides post-MVP.
- **Mode promotion / demotion** — explicit transition between modes, always logged as a `ModeChange`.
- **Variance** — `(actual - predicted) / predicted`. Computed per metric (cost, co2e, latency) by the Validation Service.

Never substitute "mode" with "tier" or "plan." Never call a Recommendation a "suggestion" or "tip."

---

## How to ask me clarifying questions

If a request is ambiguous, ask one focused question and stop. Do not produce code based on a guess. The exception is when the design doc resolves the ambiguity — then proceed and cite the section.

If a request conflicts with a design principle, do not silently comply. Surface the conflict and ask whether to proceed against the principle or revise the request.

---

## Useful project commands

```bash
# Local stack
docker compose -f infra/docker-compose.yml up -d

# Backend
cd backend
uv sync                              # or `pip install -e ".[dev]"`
alembic upgrade head
python -m app.db.seed
uvicorn app.main:app --reload
pytest -xvs
ruff check . && mypy app

# Frontend
cd frontend
pnpm install
pnpm dev
pnpm test
pnpm typecheck

# CLI / SDK (after Phase 12)
cd cli && pip install -e .
carbonctl submit ./examples/training-job.yaml
```

---

## Reference docs (load on demand with `@docs/...`)

- `@docs/DESIGN.md` — full architecture spec, source of truth.
- `@docs/PROGRESS.md` — phase checklist; read at start of every session.
- `@docs/PRINCIPLES.md` — standalone copy of the five principles.
- `@docs/METHODOLOGY.md` — public baseline + variance methodology.
- `@docs/POLICY_DSL.md` — policy language reference (after Phase 7).
- `@docs/DECISIONS.md` — ADRs.
- `@docs/BUGS.md` — bug log (after Phase 14).
