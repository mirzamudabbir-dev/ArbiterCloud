# Project: AI Carbon Optimization Platform

A multi-tenant SaaS that measures, simulates, optimizes, and (optionally) enforces energy and carbon decisions for AI workloads. **FinOps-first for GPU workloads, with carbon as a built-in second axis.** Cost is the hook; carbon is the wedge.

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

## How to use the design docs

**Never read `@docs/DESIGN.md` directly.** It is 840+ lines — reading it whole wastes your entire context budget. Instead:

1. **At session start:** read `@docs/DESIGN.index.md` (the section map, ~60 lines). It tells you exactly which slice to load for your current step.
2. **Per step:** load only the slice(s) listed for that step. Each slice is 80–150 lines.
3. **When referencing sections in chat:** cite by section number (e.g. §5.5). Do not re-read or re-emit the section.

| Slice | Covers | Steps |
|-------|--------|-------|
| `DESIGN.arch.md` | §1–4 Principles, Overview, Modes, Architecture | 1, 3 |
| `DESIGN.services.md` | §5 All service components | 4–9, 12–14 |
| `DESIGN.data.md` | §8 All ORM models + indexes | 2 + any schema work |
| `DESIGN.api.md` | §7 All API endpoints + contracts | 3, 6–10, 12–13 |
| `DESIGN.ops.md` | §6 Observability | 11 |
| `DESIGN.structure.md` | §9 Authoritative repo tree | 1 + file placement |

Path-scoped `CLAUDE.md` files exist in `backend/` and `frontend/` with stack-specific rules. They load only when working in those directories.

---

## Always do

- **Read `@docs/PROGRESS.md` first** to know what phase the build is in.
- **Tests before implementation.** Write the failing test, run it, then implement. No exceptions.
- **Run the full local check before saying "done":** `pytest`, `ruff check`, `mypy`, `tsc --noEmit`, frontend `vitest`.
- **Use plan mode for multi-file changes, schema changes, migrations, or anything touching the optimizer.** Add `ultrathink` for architecture decisions.
- **Reference design sections by number** (e.g. §5.5) — don't paste them. The slice file is the source of truth.
- **Update `@docs/PROGRESS.md`** at the end of every session.
- **Keep functions small and named after what they do.** No `process()`, `handle()`, `manage()` — be specific.
- **Type everything.** No `Any` in Python, no `any` in TypeScript. If you need to escape, use `# type: ignore[reason]` with a real reason or a `// @ts-expect-error` with explanation.
- **`tenant_id` on every multi-tenant table and every query.** Cross-tenant leaks are the single worst bug class. This includes `ExternalAccountLink` and `Subscription`.
- **Every `Recommendation` row carries its `naive_default_baseline`.** This is how savings are computed. Treat it as a required field.
- **Every prediction we make gets a `confidence` score and a `source`.** Never produce numbers without provenance.

---

## Never do

- Do not read `@docs/DESIGN.md` directly. Use the slice files.
- Do not produce a `Recommendation` with confidence below the tenant threshold. Return a `DataRequest`.
- Do not implement features outside the GPU-workload scope (general cloud cost, K8s rightsizing, web-app perf). Push back on the user if asked.
- Do not start tenants in any mode other than `shadow`. Promotion requires an explicit `ModeChange` with a user_id and reason.
- Do not hide the validation/variance UI behind a flag, beta gate, or paid tier. It ships visible.
- Do not add `Any`/`any` types to silence the type-checker.
- Do not run synchronous calls into the optimizer from API request handlers. Always go through the queue.
- Do not modify migration files after they've been applied to any environment. Add a new migration.
- Do not add files outside the structure in `@docs/DESIGN.structure.md` without explicit approval.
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
- **`account_type`** — `organization` | `individual`. Tenant-level, controls onboarding flow and UI surfaces (e.g. Policies nav, Billing section). Independent of `plan` (`free`/`pro`/`enterprise`), which controls quotas and billing — don't conflate the two.

Never substitute "mode" with "tier" or "plan." Never call a Recommendation a "suggestion" or "tip."

---

## How to ask me clarifying questions

If a request is ambiguous, ask one focused question and stop. Do not produce code based on a guess. The exception is when the design slice resolves the ambiguity — then proceed and cite the section number.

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

## Reference docs

| File | When to load |
|------|-------------|
| `@docs/DESIGN.index.md` | **Session start** — always, instead of DESIGN.md |
| `@docs/DESIGN.arch.md` | Steps 1, 3; architecture decisions |
| `@docs/DESIGN.services.md` | Steps 4–9, 12–14 |
| `@docs/DESIGN.data.md` | Step 2; any schema/migration work |
| `@docs/DESIGN.api.md` | Steps 3, 6–10, 12–13 |
| `@docs/DESIGN.ops.md` | Step 11 |
| `@docs/DESIGN.structure.md` | Step 1; file placement questions |
| `@docs/PROGRESS.md` | **Session start** — always |
| `@docs/PRINCIPLES.md` | Escalation only; principles are already in this file |
| `@docs/METHODOLOGY.md` | Step 10 (reporting) |
| `@docs/POLICY_DSL.md` | Step 8 (policy engine) |
| `@docs/DECISIONS.md` | ADR review |
| `@docs/BUGS.md` | Step 15 and bug-fix sessions |
