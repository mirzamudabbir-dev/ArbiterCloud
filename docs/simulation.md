# ArbiterCloud — Simulation Runbook

Load this file at the start of any simulation session. It contains every rule, formula,
catalog reference, and service call needed to design and execute a new workload simulation
without reading the codebase.

Past simulation reports live in `docs/simulation-reports/`.

---

## Simulation Account (always use this — never create a new tenant)

| Field | Value |
|---|---|
| Email | `mirzadev2712@gmail.com` |
| Tenant name | `Individual Test` |
| Tenant ID | `c09cce30-aa9f-4313-a910-993ac37c76a1` |
| User ID | `4c2cfb74-48cd-48dc-81fe-f12da6646047` |
| Role | `engineer` |

All simulations run as this user against the deployed Fly.io backend. Never insert a new
tenant or user. The script looks up this account by email at startup.

---

## How to Run (deployed backend — always)

```bash
# 1. Open a Fly.io DB tunnel (keep this running in a separate terminal)
fly proxy 5434:5432 -a arbiter-db

# 2. From backend/ — run the simulation with deployed env vars
DATABASE_URL="postgresql+asyncpg://postgres:mudabbirmirza2712@localhost:5434/carbon" \
REDIS_URL="redis://default:d9a87208811541fb909e81b95f1b43f1@fly-arbiter-redis.upstash.io:6379" \
uv run python scripts/simulate_workload.py
```

Results are immediately visible in the live dashboard after the script finishes.

### Local stack (fallback only — not the default)

```bash
docker-compose -f infra/docker-compose.yml up -d db redis   # v1 binary, hyphenated
uv run alembic upgrade head
uv run python -m app.db.seed
uv run python scripts/simulate_workload.py
```

When running locally, the simulation account does not exist — the old `_create_tenant_and_user()`
path must be restored temporarily. Avoid this unless the deployed backend is down.

---

## Script Location and Structure

**File:** `backend/scripts/simulate_workload.py`  
**Entry point:** `asyncio.run(main())`  
**Pattern:** calls service functions directly — no HTTP server, no RQ worker, no subprocess.
All steps run inside a single `asyncio.run()` call so the event loop stays alive across
`get_session()` context managers.

**Key function — tenant/user lookup (step 2):**

```python
_SIM_USER_EMAIL = "mirzadev2712@gmail.com"

async def _lookup_tenant_and_user() -> tuple[Tenant, User]:
    async with get_session(tenant_id=None) as db:
        user_res = await db.execute(select(User).where(User.email == _SIM_USER_EMAIL))
        user = user_res.scalar_one()
        tenant_res = await db.execute(select(Tenant).where(Tenant.id == user.tenant_id))
        tenant = tenant_res.scalar_one()
    return tenant, user
```

**Mode promotion guard (step 6):** the script only promotes if the tenant is currently in
`shadow`. If already in `advisory` or higher, it skips the promotion silently. This prevents
`AuthorizationError` on repeated runs against the same tenant.

---

## Deployed Database Credentials

| Field | Value |
|---|---|
| App | `arbiter-db` (Fly.io) |
| Tunnel command | `fly proxy 5434:5432 -a arbiter-db` |
| DATABASE_URL | `postgresql+asyncpg://postgres:mudabbirmirza2712@localhost:5434/carbon` |
| REDIS_URL | `redis://default:d9a87208811541fb909e81b95f1b43f1@fly-arbiter-redis.upstash.io:6379` |

Retrieved via: `fly ssh console -a arbiter-backend -C "printenv DATABASE_URL REDIS_URL"`

---

## Seeded Catalog (deployed DB — confirmed seeded 2026-06-09)

### AI Models

| Name | Family | Parameters | Default Precision |
|---|---|---|---|
| `llama-3-8b` | llama-3 | 8B | bf16 |
| `llama-3-70b` | llama-3 | 70B | bf16 |
| `mistral-7b` | mistral | 7B | bf16 |
| `gpt-style-7b` | gpt | 7B | fp16 |
| `stable-diffusion-xl` | stable-diffusion | 3.5B | fp16 |

### Hardware

| Model | Vendor | TDP (W) | FLOPS FP16 (T) | Memory (GB) | Class |
|---|---|---|---|---|---|
| `A100-SXM4-40GB` | NVIDIA | 400 | 312 | 40 | high |
| `A100-SXM4-80GB` | NVIDIA | 400 | 312 | 80 | high |
| `H100-SXM5-80GB` | NVIDIA | 700 | 989 | 80 | ultra |
| `L4` | NVIDIA | 72 | 121 | 24 | mid |

### Regions

| Code | Name | Country | Avg gCO₂/kWh |
|---|---|---|---|
| `us-east-1` | US East (N. Virginia) | US | **380** |
| `us-west-2` | US West (Oregon) | US | **100** |
| `eu-west-1` | EU West (Ireland) | IE | **280** |
| `eu-north-1` | EU North (Stockholm) | SE | **40** |
| `ap-northeast-1` | Asia Pacific (Tokyo) | JP | **470** |
| `ap-southeast-1` | Asia Pacific (Singapore) | SG | **430** |
| `sa-east-1` | South America (São Paulo) | BR | **90** |
| `ca-central-1` | Canada (Central) | CA | **30** |

### Egress costs (USD/GB) from `us-east-1`

| Destination | Rate |
|---|---|
| us-west-2 | $0.02 |
| eu-west-1 | $0.05 |
| eu-north-1 | $0.05 |
| ca-central-1 | $0.02 |
| ap-northeast-1 | $0.08 |
| ap-southeast-1 | $0.08 |
| sa-east-1 | $0.05 |

Default fallback for any unlisted destination: **$0.09/GB**. Same-region: **$0.00**.

### Efficiency Profiles

Only (model, hardware) pairs listed here get exact-match confidence. All others fall back.

| Model | Hardware | Precision | Utilization | Confidence Floor |
|---|---|---|---|---|
| llama-3-8b | A100-SXM4-80GB | bf16 | 0.82 | **0.85** |
| llama-3-8b | H100-SXM5-80GB | bf16 | 0.78 | **0.85** |
| llama-3-70b | A100-SXM4-80GB | bf16 | 0.88 | **0.80** |
| llama-3-70b | H100-SXM5-80GB | bf16 | 0.84 | **0.82** |
| mistral-7b | A100-SXM4-40GB | bf16 | 0.80 | **0.83** |
| mistral-7b | L4 | int8 | 0.75 | **0.75** |
| gpt-style-7b | A100-SXM4-40GB | fp16 | 0.79 | **0.72** |
| stable-diffusion-xl | A100-SXM4-40GB | fp16 | 0.88 | **0.80** |

Unlisted pairs: `utilization = 0.70`, `confidence = 0.30`.

---

## Workload Classes (exactly these five — never invent new ones)

```
latency_critical_inference
background_inference
training
fine_tuning
eval_experiment
```

---

## Formulas (implemented in `brute_force.py`)

```
energy_kWh   = (tdp_watts × utilization × duration_hours) / 1000
co2e_kg      = energy_kWh × region_gco2_per_kwh / 1000
cost_usd     = energy_kWh × 0.10           # flat rate — no spot/on-demand yet
egress_usd   = data_size_gb × egress_rate  # 0 if same-region
latency_ms   = duration_hours × 3_600_000
```

**Objective function** (lower = better):

```
score = 0.4 × norm(cost_usd)
      + 0.3 × norm(co2e_kg)
      + 0.2 × norm(egress_usd)
      + 0.1 × locality_penalty   # 0 = same region, 1 = different
```

`norm()` = min-max normalisation across all candidates evaluated together.

**Variance formula:**

```
variance = (actual - predicted) / predicted
```

---

## Confidence Rules

| Situation | Confidence | Utilization |
|---|---|---|
| Exact profile match (delta = 0.0) | `confidence_floor` from profile | `avg_utilization` from profile |
| Near match (delta < 0.5) | `max(0.4, 0.6 - delta)` | `avg_utilization` from profile |
| Far / no profile (delta ≥ 0.5) | **0.30** | **0.70** heuristic |

**Suppression rule:** if `best.confidence < tenant.confidence_threshold` (default 0.5),
return a `DataRequest` — never a `Recommendation`.

---

## Operational Mode Rules

```
shadow → advisory → gated → autonomous
```

- `mode_service.promote()` enforces upward-only movement — lower/equal raises `AuthorizationError`.
- Auto-demotion: mean combined 7-day variance > 25% AND ≥ 3 records → demote one step.
- `apply_recommendation()` requires advisory or above.
- Every mode change writes a `ModeChange` row + audit log entry.

**Thresholds:** `sustained_threshold = 0.25`, `min_records_for_demotion = 3`

---

## Service Function Signatures

```python
# Look up simulation account
async def _lookup_tenant_and_user() -> tuple[Tenant, User]   # reads by _SIM_USER_EMAIL

# Submit workload — returns (Workload, WorkloadProfile | DataRequest)
await workload_service.submit_workload(
    data: WorkloadCreate, tenant: Tenant, db: AsyncSession,
    carbon_gco2_per_kwh: float = 380.0,
)

# Run optimizer inline (bypasses RQ worker)
await optimizer.engine.run_optimization(
    workload: Workload, tenant: Tenant, db: AsyncSession,
    carbon_gco2_per_kwh: float = 380.0,
) -> Recommendation | DataRequest

# Promote tenant mode (only call if current mode is shadow)
await mode_service.promote(
    tenant_id: uuid.UUID, to_mode: OperationalMode,
    user_id: uuid.UUID, reason: str, db: AsyncSession,
) -> ModeChange

# Apply recommendation (requires advisory+)
await workload_service.apply_recommendation(
    workload_id: uuid.UUID, tenant: Tenant, db: AsyncSession,
) -> RecommendationApplyResponse

# Record a completed run
await workload_service.create_run(
    workload_id: uuid.UUID, tenant_id: uuid.UUID,
    data: WorkloadRunCreate, db: AsyncSession,
) -> WorkloadRun

# Record variance validation inline (bypasses RQ validation worker)
await validation_service.record_validation(
    run: WorkloadRun, db: AsyncSession,
) -> ValidationRecord | None

# Auto-demotion check
await validation_service.check_and_demote_if_needed(
    tenant_id: uuid.UUID, db: AsyncSession,
) -> bool

# Shadow savings report
await reporting_service.get_shadow_savings(
    tenant_id: uuid.UUID, db: AsyncSession,
) -> ShadowSavingsReport

# Validation rolling summary (7/30/90-day)
await validation_service.get_summary(
    tenant_id: uuid.UUID, db: AsyncSession,
) -> ValidationSummary
```

---

## WorkloadCreate Schema

```python
WorkloadCreate(
    name="<model>-sim-<class>",             # e.g. "mistral-7b-sim-training"
    workload_class="<one of five classes>",
    model_id=<uuid from catalog>,
    framework="pytorch",                    # or "tensorflow", "jax"
    submitted_config={
        "hardware_id": str(<uuid>),
        "region": "<region code>",
        "precision": "bf16",                # or "fp16", "int8"
        "estimated_duration_hours": <float>,
    },
    sla={"max_cost_usd": <float>},
    data_location="<region code>",
    data_size_gb=<float>,
    allowed_regions=["us-east-1", ...],
)
```

## WorkloadRunCreate Schema

```python
WorkloadRunCreate(
    started_at=datetime,
    finished_at=datetime,
    actual_co2e_kg=<float>,
    actual_cost_usd=<float>,
    actual_latency_ms=<float>,
    actual_energy_kwh=<float>,
    hardware_used=rec.config["hardware_model"],
    region=rec.config["region"],
)
```

---

## Variance Injection Convention

Standard realistic noise (within 15% target, won't trigger auto-demotion):

```python
actual_co2e    = rec.predicted_co2e_kg    * 1.07   # +7%
actual_cost    = rec.predicted_cost_usd   * 0.97   # -3%
actual_latency = rec.predicted_latency_ms * 1.04   # +4%
actual_energy  = actual_co2e / 0.03               # back-derive at 30 gCO₂/kWh
```

To test auto-demotion: use `* 1.30` on co2e and cost, run ≥ 3 times.
To test DataRequest suppression: choose a (model, hardware) pair not in the efficiency profiles
table so confidence = 0.30 < 0.50 threshold.

---

## Session Management Rules

```python
# Unscoped — catalog lookups, tenant/user lookup
async with get_session(tenant_id=None) as db: ...

# Tenant-scoped — all workload/recommendation/run/validation operations
async with get_session(tenant_id=tenant.id) as db: ...
```

After any call that mutates `tenant.operational_mode` (e.g. `mode_service.promote()`),
re-fetch the tenant object before the next service call — the in-memory object is stale.

---

## 10-Step Execution Plan

| Step | What | Notes |
|---|---|---|
| 1 | Look up model + hardware UUIDs | `select(AIModel)`, `select(Hardware)` |
| 2 | Load simulation tenant + user by email | `_lookup_tenant_and_user()` |
| 3 | Submit workload (naive-default config) | `submit_workload()` |
| 4 | Run optimizer inline | `run_optimization()` — bypasses RQ |
| 5 | Print recommendation vs baseline | read `rec.naive_default_baseline` |
| 6 | Promote to advisory if still in shadow | `mode_service.promote()`, then re-fetch tenant |
| 7 | Apply recommendation | `apply_recommendation()` |
| 8 | Create WorkloadRun with injected actuals | `create_run()` |
| 9 | Record validation inline | `record_validation()` + `check_and_demote_if_needed()` |
| 10 | Print final report | `get_shadow_savings()` + `get_summary()` |

---

## Output Tables (use `rich` — already installed)

Print in this order:

1. **Naive-Default Baseline Profile** — co2e_kg, cost_usd, egress_cost_usd, energy_kwh, confidence, source
2. **Recommendation vs Baseline** — hardware, region, co2e, cost, egress, latency, confidence, savings
3. **Prediction Accuracy** — predicted, actual, variance%, ±15% target check
4. **Shadow Savings** — period, total CO₂e saved, total cost saved, by workload class
5. **Validation Summary** — 7/30/90-day rolling windows + sustained variance status

---

## Rules for Designing New Scenarios

1. **Only use models and hardware from the seeded catalog.** Unknown IDs cause FK errors or
   DataRequests at step 3.

2. **Baseline must be beatable.** Use a high-TDP GPU (A100, H100) in a dirty-grid region
   (us-east-1: 380, ap-northeast-1: 470). The optimizer will find L4 or a cleaner region.

3. **Dataset size drives the hardware-vs-region trade-off.**
   - > ~50 GB: egress penalty dominates → optimizer stays in same region, switches GPU.
   - < ~10 GB: optimizer can move to a cleaner region (eu-north-1: 40, ca-central-1: 30).

4. **Include at least one clean-grid region in `allowed_regions`** (eu-north-1, ca-central-1,
   us-west-2, sa-east-1) so the optimizer has a carbon improvement available.

5. **SLA `max_cost_usd` must pass at least one candidate.** $500 always works. Tight limits
   (e.g. $0.01) are useful for testing SLA-gated scenarios where fewer candidates survive.

6. **Use `background_inference` or `training`** unless specifically testing latency-sensitive
   behaviour.

7. **Verify an EfficiencyProfile exists** for the (model, hardware) baseline pair before
   running. If not, confidence = 0.30 → DataRequest at step 3. See the profiles table above.

8. **Workload name pattern:** `<model>-sim-<class>`, e.g. `mistral-7b-sim-training`.

9. **Save a report to `docs/simulation-reports/`** after each run.
   Filename: `YYYY-MM-DD-<model>-<class>.md`.

---

## Common Failure Modes

| Symptom | Cause | Fix |
|---|---|---|
| `scalar_one()` fails at catalog lookup | Model/hardware name not in seed | Check names against catalog tables above |
| `DataRequest` at step 3 | Profile confidence 0.30 < threshold 0.50 | Use a pair that has an EfficiencyProfile |
| `DataRequest` at step 4 | All candidates below threshold or policy blocks all | Check `allowed_regions`, check no policy on tenant |
| `AuthorizationError` at apply_recommendation | Tenant still in shadow | Mode promotion guard failed — check step 6 logic |
| `AuthorizationError` at promote | Tenant already at advisory or above | The guard skips promotion correctly — check the guard condition |
| Shadow savings shows $0 | Promotion and recommendation share the same timestamp | Expected artifact in simulation; not a bug in production |
| Auto-demotion triggered unexpectedly | Injected variance > 25% on ≥ 3 records | Use standard ×1.07 / ×0.97 / ×1.04 multipliers |
| `fly proxy` port conflict | Port 5434 already in use | `lsof -ti:5434 \| xargs kill` then re-run proxy |
| DB connection refused via proxy | Proxy not running | Start `fly proxy 5434:5432 -a arbiter-db` first |
