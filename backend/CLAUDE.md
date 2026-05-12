# Backend — CLAUDE.md

Loads when working in `backend/`. Adds backend-specific rules to the root `@CLAUDE.md`.

---

## Backend stack specifics

- Python 3.12. Use modern syntax: `match` statements, `|` unions, `Self` type, `TypedDict` with `NotRequired`.
- FastAPI with full async handlers. No sync route handlers in production code.
- SQLAlchemy 2.x ONLY. Use `Mapped[]` annotations and `select()`, never the legacy 1.x query API.
- Pydantic v2 ONLY. Use `model_config`, `Field()`, `model_validate`, `model_dump`. Never v1's `Config` class or `dict()`.
- Alembic for migrations. Never hand-edit the DB.

---

## Module rules

- **`app/api/v1/`** — thin route handlers only. They parse input, call services, format output. No business logic.
- **`app/services/`** — all business logic. Pure functions where possible; classes only when state is needed.
- **`app/models/`** — SQLAlchemy ORM. No methods beyond serialization helpers.
- **`app/schemas/`** — Pydantic. Separate `Create`, `Update`, `Read` variants.
- **`app/adapters/`** — external system clients. Interface in `base.py`, implementations alongside. Adapters are injected via DI, never imported directly into services.
- **`app/workers/`** — queue consumers. Idempotent. Re-processing the same message must produce the same result.
- **`app/core/`** — auth, tenancy, exceptions, observability. No business logic.

If you find yourself wanting to import a service into a route handler that already does what you need, the route handler is too thick. Move logic into the service.

---

## Database rules

- Every multi-tenant table has `tenant_id: Mapped[UUID]` with FK to `tenants.id`.
- Every table has `id`, `created_at`, `updated_at` via a `TimestampedBase` mixin.
- Time-series tables (`WorkloadRun`, `CarbonIntensitySample`, `ValidationRecord`, `AuditLog`) are TimescaleDB hypertables. The `create_hypertable` SQL goes inside Alembic migrations as `op.execute(...)`.
- Indexes from `@docs/DESIGN.md` section 8 are mandatory. Add more if a query plan needs them; don't remove existing ones.
- Migrations are forward-only. Never edit a migration that's been applied. Write a new one.
- All queries inside a request automatically filter by `tenant_id` via the session-scoped event listener. Tests must verify this isolation directly.

---

## Async, queues, and side effects

- The optimizer runs in a worker, never in a request handler. Submitting a workload returns a `job_id`; the recommendation is fetched separately.
- Webhook delivery is async with retries (exponential backoff, max 5 attempts).
- Long-running work (reports, calibration jobs) returns a job_id and a polling endpoint.
- All external API calls (WattTime, Electricity Maps, S3) go through adapters with circuit breakers and timeouts. No bare `requests.get` or `httpx.get` in service code.

---

## Testing rules

- Use `pytest` + `pytest-asyncio` + `httpx.AsyncClient` for API tests.
- Database tests use a per-test transaction that rolls back. No fixture pollution.
- Mock external APIs at the adapter boundary, not the HTTP library. Inject a fake adapter via DI override.
- Every PR includes:
  - Unit tests for new functions
  - Integration tests for new endpoints
  - At least one cross-tenant isolation test if the feature touches tenant-scoped data
- Trivial tests (asserting that a constructor sets attributes) don't count. Tests prove behavior, not syntax.
- Coverage target: ≥ 85% on services, ≥ 95% on the optimizer and policy engine. The optimizer is the trust core.

---

## Performance rules

- API p95 < 200ms for read endpoints, < 500ms for writes (excluding optimizer).
- Optimizer worker p95 < 5s for single-workload optimization at MVP scope.
- N+1 queries are bugs. Use `selectinload()` / `joinedload()` aggressively.
- Carbon-data calls are cached in Redis with 5-min TTL. Never call the carbon adapter inside a loop.
