# Individual User Expansion — Plan

> **Load this file at the start of any session working on the individual-user
> ("RunPod / solo GPU renter") expansion.** It is a planning slice, written in
> the same style as `DESIGN.*.md`. It does not replace those slices — it adds
> to them. Cite sections as **§IND-N**.
>
> Status: **planning only — nothing in this file has been built yet.**
> Nothing here is implemented until a step below is checked off and
> `docs/PROGRESS.md` is updated.
>
> **Approved:** new adapter category `app/adapters/compute_accounts/`, new
> API routers (`integrations.py`, `billing.py`), new frontend
> `routes/onboarding/` — all granted explicit approval against
> `DESIGN.structure.md` (§IND-14 item 3 resolved).
>
> **Provider scope:** RunPod is the **first** provider, not the only one.
> `ComputeAccountAdapter` (§IND-7) is deliberately provider-agnostic — Vast.ai,
> Lambda Labs, Paperspace, CoreWeave, etc. are the same shape (API key → list
> rented instances → cost/hour) and slot in as additional adapters later
> without touching the data model, sync service, or API contracts.

---

## §IND-0. Feasibility verdict

**Feasible, and a good strategic fit — with three real risks to manage.**

The platform today is GPU-workload-native (principle #1), already has a
`free` tenant plan, an account-agnostic `HardwareAdapter` registry
(`app/adapters/hardware/*`), and a confidence/`DataRequest` mechanism
(principle #2) that was *built for exactly this kind of cold-start problem*.
RunPod individuals are arguably a **purer** fit for the product than
enterprise tenants: 100% of their spend is GPU rental, billed by the second,
with near-real-time cost data we can use as validation actuals (principle #4)
almost for free.

**The three real risks:**

1. **Cold start / no model identification.** Enterprise tenants submit a
   `Workload` with a known `model_id`. An individual's RunPod pod is "whatever
   container they launched" — we usually won't know the model. The optimizer's
   `EfficiencyProfile` lookups are keyed on `(model_id, hardware_id, precision)`.
   → Mitigation (resolved): a new **hardware-equivalence recommendation path**
   that compares `(hardware, region, price, carbon)` without needing a model
   match, gated by a new `ProfileSource.HARDWARE_EQUIVALENCE` with its own
   confidence floor — **plus** a cheap **container-image heuristic** in pod
   sync (§IND-8) that maps known image names (`ollama/ollama`,
   `vllm/vllm-openai`, `runpod/pytorch`, etc.) to a `workload_class` and model
   family, upgrading confidence above threshold for a meaningful share of
   pods. Falls back to `DataRequest` (suggested_action =
   `"classify_workload"`) when neither applies — principle #2 is preserved,
   not bent.

2. **Write/execute actions on a user's live pod are destructive.** Stopping a
   RunPod community-cloud pod can destroy ephemeral disk contents. Principle
   #3 already says every tenant starts in `shadow`, but for individuals we go
   further: **MVP does not implement `execute` (i.e. no write calls to the
   provider API) for pod-synced workloads at all**, in any mode. Resolved
   middle ground: recommendations include a **"Deploy this config" deep link**
   to the provider's own pod-creation console, pre-filled with the
   recommended GPU type/datacenter (§IND-11) — the user reviews and clicks
   "Deploy" on RunPod's UI themselves; we never call a write endpoint. A full
   automated migration flow (new pod → verify → terminate old) remains a
   separate, explicitly-approved future ADR.

3. **Self-serve billing and support at higher volume.** Enterprise tenants are
   few and high-touch. Individuals are many, self-serve, and higher fraud/
   chargeback risk. → Stripe Checkout + customer portal (off-the-shelf).
   Resolved free-tier caps: **`plan=free` = 1 connected external account, up
   to 10 tracked pods, sync every 30 min; `plan=pro` = unlimited pods, sync
   every 5 min.** No new support infra promised in this plan.

**Net:** proceed. Scope is additive — no existing enterprise table, endpoint,
or page is removed or behaviorally changed. New tenants choose
`account_type: individual` at signup; everything individual-specific is
gated on that flag or on the presence of an `ExternalAccountLink`.

---

## §IND-1. Principle compliance check

| # | Principle | Effect of this expansion |
|---|---|---|
| 1 | GPU workloads only | **Strengthened.** RunPod = 100% GPU rental. No scope creep. |
| 2 | No low-confidence recommendations | New `HARDWARE_EQUIVALENCE` profile source + confidence floor; `DataRequest("classify_workload")` for true cold start. No relaxation of the threshold. |
| 3 | Shadow-first ladder | Individuals start in `shadow` like everyone else. **`execute` is additionally disabled entirely for RunPod-linked workloads in MVP** — stricter than the existing rule, not looser. |
| 4 | Variance always visible | Pod-sync gives second-by-second actual cost → richer `WorkloadRun`/`ValidationRecord` data than most enterprise tenants have on day one. `/validation` page unchanged, still mandatory, still unflagged. |
| 5 | Data locality in objective | RunPod datacenters get `Region` rows with real `egress_cost_per_gb` and `avg_gco2_per_kwh`. Individuals default `allowed_regions = []` (no residency constraint) unless they set one — this is a *default*, not a principle exception. |

If any step below turns out to need an exception to one of these, **stop and
ask** rather than proceeding — per root `CLAUDE.md`.

---

## §IND-2. New domain vocabulary

Add these terms to the domain vocabulary (root `CLAUDE.md` + `DESIGN.index.md`)
once built — use them exactly:

- **Account type** — `organization` | `individual`. Tenant-level. Determines
  onboarding flow and which UI surfaces are shown. Does **not** change any
  data model, RBAC, or API contract beyond what's listed here.
- **External account link** — a tenant's connection to a third-party compute
  provider (RunPod first). Stores a scoped, encrypted credential and sync
  state. Not a `Tenant`, not a `User` — its own table.
- **Pod** — RunPod's term for a rented GPU instance. Maps 1:1 to a `Workload`
  with `metadata.source = "runpod_pod_sync"`.
- **Hardware-equivalence recommendation** — a `Recommendation` produced by
  comparing `HardwareUnit` specs (flops_class, memory, price, region carbon
  intensity) directly, without an `EfficiencyProfile` model match. Carries
  `source = "hardware_equivalence"` and a lower confidence ceiling.
- **Pod sync** — the periodic job that reads a tenant's RunPod pods and
  creates/updates `Workload` + `WorkloadRun` rows.

**`account_type` vs. `plan` — independent axes.** `account_type`
(`organization`/`individual`) controls onboarding flow and UI surfaces.
`plan` (`free`/`pro`/`enterprise`) controls quotas and billing. An
`individual` tenant can be `free` or `pro`; an `organization` tenant is
currently always `pro`/`enterprise`. Don't conflate the two — e.g. don't
gate the pod-sync interval or pod cap (§IND-8) on `account_type`, gate it on
`plan`.

---

## §IND-3. Data model changes

All new tables follow existing conventions: `id`, `tenant_id`, `created_at`,
`updated_at` via `TimestampMixin`, `tenant_id` FK + index.

### 3.1 `app/core/enums.py` — additions (no migration needed, plain strings)

```python
class AccountType(StrEnum):
    ORGANIZATION = "organization"
    INDIVIDUAL = "individual"

class ExternalProvider(StrEnum):
    RUNPOD = "runpod"

class ExternalLinkStatus(StrEnum):
    CONNECTED = "connected"
    SYNCING = "syncing"
    ERROR = "error"
    REVOKED = "revoked"

class SubscriptionStatus(StrEnum):
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELED = "canceled"
    INCOMPLETE = "incomplete"
```

Extend existing `ProfileSource`:
```python
class ProfileSource(StrEnum):
    TELEMETRY = "telemetry"
    MODEL_ESTIMATE = "model_estimate"
    SIMILARITY_ESTIMATE = "similarity_estimate"
    FALLBACK = "fallback"
    CALIBRATION = "calibration"          # already added in 2026-06-09 session
    HARDWARE_EQUIVALENCE = "hardware_equivalence"   # NEW
```

Extend existing `WorkloadClass`? **No.** RunPod pods default to
`background_inference` until classified — no new workload class needed
(don't invent classes per root `CLAUDE.md`).

### 3.2 `app/models/tenant.py` — modify

Add one column:
```python
account_type: Mapped[str] = mapped_column(
    String(20), nullable=False, default=AccountType.ORGANIZATION
)
```
Backfill existing tenants to `organization` in the migration (default handles
new rows).

### 3.3 NEW `app/models/external_account.py`

```python
class ExternalAccountLink(Base, TimestampMixin):
    __tablename__ = "external_account_links"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True)
    provider: Mapped[str] = mapped_column(String(30), nullable=False)       # ExternalProvider
    external_account_id: Mapped[str] = mapped_column(String(255), nullable=False)
    encrypted_credential: Mapped[str] = mapped_column(Text, nullable=False)  # Fernet-encrypted API key
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=ExternalLinkStatus.CONNECTED)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_sync_error: Mapped[str | None] = mapped_column(String(512), nullable=True)
```

Index: `external_account_links (tenant_id, provider)` unique — one link per
provider per tenant at MVP.

### 3.4 NEW `app/models/billing.py`

```python
class Subscription(Base, TimestampMixin):
    __tablename__ = "subscriptions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False, index=True, unique=True)
    stripe_customer_id: Mapped[str] = mapped_column(String(255), nullable=False)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(255), nullable=True)
    plan: Mapped[str] = mapped_column(String(20), nullable=False)            # TenantPlan
    status: Mapped[str] = mapped_column(String(20), nullable=False, default=SubscriptionStatus.INCOMPLETE)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```

### 3.5 `app/models/workload.py` — modify

`model_id` is currently `Mapped[uuid.UUID]` non-null FK to `models`. For
pod-synced workloads we usually don't know the model.

**Decision:** do **not** make `model_id` nullable (ripples through
`WorkloadProfile`, optimizer, similarity service — too invasive and risks
breaking the principle-#4 baseline math for every existing tenant).

Instead: seed one sentinel row in `models`:
```json
{ "name": "unidentified-workload", "family": "unknown", "architecture": "unknown",
  "parameter_count": 0, "framework": "unknown", "default_precision": "fp16" }
```
Pod-synced workloads point `model_id` at this sentinel until the user
classifies them (or the classifier infers a real model from the container
image — post-MVP). The optimizer checks `model.name == "unidentified-workload"`
and routes to the hardware-equivalence path (§IND-6) instead of
`EfficiencyProfile` lookup.

**Catalog visibility (decision):** `GET /catalog/models` (and the frontend
catalog browser) **excludes** the `unidentified-workload` sentinel — add a
`WHERE name != 'unidentified-workload'` filter (or a boolean
`is_internal`/`hidden` column if a second sentinel is ever needed — but don't
add a column for a single row; a name-based filter in `catalog_service.py`
is sufficient at MVP). It's an internal routing marker, not a model an
enterprise tenant should see in a model picker.

Add one new `metadata` convention (no schema change — `metadata: JSONB`
already exists): pod-synced workloads set
`metadata = {"source": "runpod_pod_sync", "external_pod_id": "...", "datacenter_id": "..."}`.

### 3.6 Migration `0009_individual_accounts.py`

- `ALTER TABLE tenants ADD COLUMN account_type VARCHAR(20) NOT NULL DEFAULT 'organization'`
- `CREATE TABLE external_account_links (...)` + unique index `(tenant_id, provider)`
- `CREATE TABLE subscriptions (...)` + unique index `(tenant_id)`
- Insert sentinel `models` row (`unidentified-workload`) — data migration via `op.execute`

No Timescale hypertables involved — none of these are time-series.

---

## §IND-4. RunPod hardware/catalog adapter (read-only, pricing + availability)

### NEW `backend/app/adapters/hardware/runpod.py`

Implements the existing `HardwareAdapter` ABC (`app/adapters/hardware/base.py`)
exactly like `nvidia.py` / `amd.py` / `tpu.py` — **no registry changes needed
beyond one `register()` call**.

```python
class RunPodHardwareAdapter(HardwareAdapter):
    vendor = "runpod"

    async def get_available_units(self, region: str) -> list[HardwareUnit]:
        ...  # calls RunPod GraphQL: gpuTypes { id, displayName, memoryInGb,
             #   communityCloud { lowestPrice { uninterruptablePrice } } } per datacenter
    async def get_price_per_hour(self, unit_id: str, region: str) -> float: ...
    def get_flops_class(self, unit_id: str) -> str: ...
```

- `region` here is a RunPod **datacenter id** (e.g. `US-KS-2`, `EU-RO-1`,
  `CA-MTL-1`), mapped 1:1 to a new `Region` row (§IND-5).
- This adapter is **registered globally** (not per-tenant) — it provides
  public catalog/pricing data, same as the existing vendor adapters. It needs
  no user credential; RunPod's GPU-type/pricing GraphQL queries are public.
- Cache responses in Redis with the existing carbon-data TTL pattern (5 min) —
  reuse the caching helper used by `app/services/carbon_service.py` (check
  for a shared cache decorator before writing a new one).
- **Feasibility note:** confirm the exact current RunPod GraphQL/REST schema
  (`https://api.runpod.io/graphql`, or the newer `rest.runpod.io/v1`) at
  implementation time — provider APIs drift. Build behind the `HardwareAdapter`
  interface so a schema change is isolated to this one file.

### `backend/seed/hardware.json` — additions

RunPod's catalog includes consumer/prosumer GPUs not in the current catalog.
Add (vendor `"NVIDIA"`, with real specs):
- `RTX-4090-24GB`
- `RTX-3090-24GB`
- `A40-48GB`
- `A6000-48GB`
- `L40-48GB`
- `H100-PCIe-80GB` (RunPod-specific SKU if specs differ from existing `H100-SXM5-80GB`)

### `backend/seed/efficiency_profiles.json` — additions

For each new hardware × the existing model catalog, add `source:
"public_benchmark"` rows with `confidence_floor` consistent with existing
public-benchmark entries (check current values before picking a number —
don't invent a new convention).

---

## §IND-5. RunPod region → carbon mapping

### `backend/seed/regions.csv` (or new `backend/seed/runpod_regions.csv`)

RunPod datacenter IDs need `Region` rows with `grid_zone`, `lat/long`, and
`avg_gco2_per_kwh` (added in migration 0008). Example mapping (verify exact
RunPod DC list and locations at build time):

| RunPod DC | Region code | Country | Notes |
|---|---|---|---|
| `CA-MTL-1` / `CA-MTL-2` | `ca-montreal-1` | Canada (Quebec) | Hydro-heavy grid — likely the lowest-carbon option, good selling point |
| `US-KS-2`, `US-KS-3` | `us-kansas-1` | USA | |
| `US-CA-2` | `us-california-1` | USA | |
| `US-TX-1`, `US-TX-3`, `US-TX-4` | `us-texas-1` | USA | |
| `US-IL-1` | `us-illinois-1` | USA | |
| `US-NC-1` | `us-northcarolina-1` | USA | |
| `US-GA-1`, `US-GA-2` | `us-georgia-1` | USA | |
| `EU-RO-1` | `eu-romania-1` | EU | |
| `EU-NL-1` | `eu-netherlands-1` | EU | |
| `EU-SE-1` | `eu-sweden-1` | EU | low-carbon Nordic grid |
| `EU-CZ-1` | `eu-czech-1` | EU | |
| `OC-AU-1` | `oc-australia-1` | Australia | |
| `AP-JP-1` | `ap-japan-1` | Japan | |

Decision needed before implementation: **reuse existing `Region` rows by
nearest grid zone, or add a new row per RunPod DC?** Recommendation: new rows
— RunPod DCs are sub-regional and the carbon-intensity wedge is sharper if we
can say "this RunPod DC specifically is on a clean grid" rather than lumping
into `us-east-1`. Flag this as a decision for the user before Step 16-C.

`avg_gco2_per_kwh` values: source from the same place `0008_region_avg_carbon.py`
sourced its existing values (electricityMaps country/zone averages) — keep
methodology consistent for `/validation` and `/reports/methodology` credibility.

---

## §IND-6. Optimizer: hardware-equivalence recommendation path

### `backend/app/services/optimizer/confidence.py` — modify

Add a branch: if `workload.model_id == sentinel_unidentified_model_id`, skip
`EfficiencyProfile` lookup entirely and call the new equivalence scorer.
Confidence ceiling for `HARDWARE_EQUIVALENCE` source should be **below** the
default `confidence_threshold` (0.5) unless the equivalence match is very
close (same `flops_class` + memory tier) — if below threshold, return
`DataRequest(reason="no_model_identified", suggested_action="classify_workload")`.

### NEW `backend/app/services/optimizer/equivalence.py`

```python
def score_equivalent_hardware(
    current_unit: HardwareUnit,
    candidate_units: list[HardwareUnit],
    region_carbon: dict[str, float],
) -> list[EquivalenceCandidate]:
    """Rank candidates by (price_per_hour, region carbon) for units with
    flops_class >= current and memory_gb >= current. No model-specific
    throughput claims — purely a hardware/region substitution."""
```

This is a **direct extension of Feature 1 (Cross-Hardware Abstraction)**,
already shipped — reuse `flops_class` matching from
`app/services/similarity.py` rather than duplicating it. Read that file
before writing this one.

### `backend/app/services/optimizer/scoring.py` / `engine.py` — modify

Wire the equivalence path as an alternate branch alongside the existing
`EfficiencyProfile`-based scoring. `Recommendation.config` and
`naive_default_baseline` schema are unchanged; only `source` on the
underlying profile/confidence record differs.

### `backend/app/schemas/recommendation.py` — modify

If `RecommendationResponse` or `WorkloadProfile`-derived schemas surface
`source` to the API/UI, add `"hardware_equivalence"` to the literal union.
Check `sdk/python/carbon_sdk/models.py` too — it hand-mirrors these and will
need the same literal added (§IND-10).

---

## §IND-7. Compute-account adapters (pod sync — read-only)

This is a **new adapter category** (approved), distinct from the public
`hardware/` catalog adapters: it reads a *specific tenant's* rented instances
using *their* credential. Designed provider-agnostic from the start —
`provider: str` on the ABC and `ExternalAccountLink.provider` mean RunPod,
Vast.ai, Lambda Labs, Paperspace, CoreWeave etc. are all future siblings of
`runpod.py` in this same package, with no changes to the sync service, API,
or data model. RunPod ships first.

### NEW `backend/app/adapters/compute_accounts/base.py`
```python
@dataclass(frozen=True)
class ExternalPod:
    external_id: str
    name: str
    gpu_type: str
    datacenter_id: str
    cost_per_hour: float
    status: Literal["running", "stopped", "exited"]
    started_at: datetime | None

class ComputeAccountAdapter(ABC):
    provider: str
    @abstractmethod
    async def list_pods(self, credential: str) -> list[ExternalPod]: ...
    @abstractmethod
    async def validate_credential(self, credential: str) -> bool: ...
```

### NEW `backend/app/adapters/compute_accounts/runpod.py`
- `validate_credential` — calls RunPod's `myself { id }` query; used at
  connect-time to confirm the API key works **before** storing it.
- `list_pods` — calls `myself { pods { id, name, desiredStatus, runtime,
  machine { gpuDisplayName, podHostId }, costPerHr, ... } }`.
- All calls go through circuit breaker + timeout per backend `CLAUDE.md`
  ("All external API calls go through adapters with circuit breakers and
  timeouts. No bare `httpx.get` in service code.") — reuse whatever
  circuit-breaker helper the carbon adapters use.
- **Credential scope:** RunPod API keys are account-wide (read+write). We
  request it but **only ever call read endpoints** in MVP. Document this
  loudly in the connect-flow UI copy (§IND-11) — "we never start, stop, or
  modify your pods."

### `backend/app/core/security.py` — modify

Add Fernet-based encrypt/decrypt helpers for `ExternalAccountLink.encrypted_credential`:
```python
def encrypt_credential(plaintext: str) -> str: ...
def decrypt_credential(ciphertext: str) -> str: ...
```
Key comes from `app/config.py` (new `EXTERNAL_CREDENTIAL_KEY` setting, Fernet
key, distinct from JWT secret). **Never log decrypted credentials** —
structlog context must redact this field; check `app/core/observability.py`
for an existing redaction list and add to it.

---

## §IND-8. Pod sync service + worker

### NEW `backend/app/services/pod_sync_service.py`

Pure-ish service function `sync_tenant_pods(tenant_id, db) -> PodSyncResult`:
1. Load `ExternalAccountLink` for tenant, decrypt credential.
2. Call `ComputeAccountAdapter.list_pods()`.
3. For each pod:
   - Upsert a `Workload` keyed on `metadata.external_pod_id` (new helper
     query — index on the JSONB field or add a dedicated
     `external_ref: Mapped[str | None]` column to `workload` — **prefer the
     dedicated column**, JSONB-keyed lookups are an anti-pattern per the
     N+1/index rules in backend `CLAUDE.md`).
   - **Image-name classification heuristic** (resolves risk #1 partially):
     look up the pod's container image against a small static table in
     `app/services/pod_sync_service.py` (e.g. `ollama/*`, `vllm/vllm-openai`
     → `latency_critical_inference` + model family from the image tag if
     present; `runpod/pytorch`, generic training images → `training`/
     `fine_tuning`). Match found → set `workload_class` and try a real
     `model_id` lookup by name in `models`. No match → fall back to
     `workload_class = background_inference`, `model_id` = sentinel
     unidentified model. Either way, `data_location` = mapped `Region.code`
     for the pod's `datacenter_id`.
   - Append a `WorkloadRun` row with `actual_cost_usd` computed from
     `cost_per_hour × elapsed_hours` since last sync, `hardware_used`,
     `region`. This is the principle-#4 actuals feed.
4. Update `ExternalAccountLink.last_synced_at` / `last_sync_error`.
5. Enqueue optimizer job for newly-created workloads (via existing queue —
   **never call the optimizer synchronously**, per backend `CLAUDE.md`).

Idempotency: re-running sync for the same pod state must not double-count
`WorkloadRun` cost — track `last_synced_at` per link and only append runs for
elapsed time since then (workers must be idempotent per backend `CLAUDE.md`).

### NEW `backend/app/workers/pod_sync_worker.py`

RQ worker on a new `pod_sync` queue. Scheduled (RQ-scheduler or equivalent
already used for `calibration_worker`) per tenant with an active
`ExternalAccountLink`, at an interval driven by `Tenant.plan`:
**`free` → every 30 min, `pro`/`enterprise` → every 5 min** (resolved free-tier
cap, §IND-0 risk 3 / §IND-14 item 4). Also enforce **max 10 tracked pods on
`free`** — pods beyond the 10th (by `started_at`) are skipped during sync and
surfaced in the UI as "upgrade to track more pods". Check how
`calibration_worker.py` is scheduled and follow the same pattern — don't
introduce a second scheduling mechanism.

---

## §IND-9. API endpoints

New router `backend/app/api/v1/integrations.py`, registered in
`app/api/v1/router.py`:

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/integrations/runpod/connect` | Body: `{api_key}`. Validates via adapter, encrypts, creates `ExternalAccountLink`. |
| GET | `/integrations/runpod` | Current link status, `last_synced_at`, pod count. |
| POST | `/integrations/runpod/sync` | Manually trigger pod sync (enqueues job; doesn't run inline). |
| DELETE | `/integrations/runpod` | Revoke — sets `status=revoked`, deletes encrypted credential. Existing `Workload` rows are kept (history), new sync stops. |

New router `backend/app/api/v1/billing.py`:

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/billing/checkout-session` | Creates Stripe Checkout session for `pro` plan, returns redirect URL. |
| POST | `/billing/portal-session` | Stripe customer portal link (manage/cancel). |
| POST | `/billing/webhook` | Stripe webhook — updates `Subscription` + `Tenant.plan`. **Public, signature-verified**, registered like `waitlist.router` (no auth dependency, first in router list). |
| GET | `/billing/subscription` | Current tenant's subscription status. |

`app/api/v1/auth.py` — modify:
- Self-serve signup endpoint (check if one already exists — `waitlist.py`
  suggests signups may currently be invite-gated). If signup is currently
  admin/invite-only, add `POST /auth/signup` accepting
  `{email, password, account_type}`. If `account_type == "individual"`,
  create tenant with `plan=free`, `operational_mode=shadow` (already the
  required default — no change needed there), skip org-invite flow.

All new endpoints: RFC 7807 errors, `tenant_id` + `request_id` in structlog
context, async handlers, thin — logic in `pod_sync_service` /
`account_link_service` / `billing_service`.

**Webhook events (decision):** add `integration.connected` and
`integration.sync_failed` to the existing event-type list in
`docs/DESIGN.api.md` §7 Webhooks (alongside `workload.completed`,
`recommendation.ready`, etc.) and to whatever enum/constant backs
`app/api/v1/webhooks.py`'s dispatch. `integration.disconnected` is
deliberately **not** a webhook event — it's user-initiated and visible in the
UI immediately, no notification needed.

### NEW `backend/app/services/account_link_service.py`
### NEW `backend/app/services/billing_service.py`

Per backend `CLAUDE.md` module rules — route handlers stay thin, business
logic here.

**Audit logging (decision):** `account_link_service` writes an `AuditLog` row
on every lifecycle transition — `integration.connected`,
`integration.disconnected`, and `integration.revoked`
(`resource_type="external_account_link"`, `payload` includes `provider` but
**never** the credential). `pod_sync_service` writes
`integration.sync_failed` when `ComputeAccountAdapter.list_pods` raises,
storing `last_sync_error` on the link as already specified in §IND-8 *and*
an `AuditLog` row so failures show up in the existing `/admin/audit` view,
not just on the settings page. Storing a third-party credential on a user's
behalf is exactly the kind of action that belongs in the audit trail.

### `backend/app/schemas/` — new files
- `external_account.py` — `ExternalAccountLinkCreate`, `ExternalAccountLinkRead`
- `billing.py` — `CheckoutSessionResponse`, `SubscriptionRead`

---

## §IND-10. SDK / CLI changes

### `sdk/python/carbon_sdk/models.py`
- Add `"hardware_equivalence"` to whatever literal mirrors `ProfileSource`/
  recommendation `source`.
- Add `ExternalAccountLink`-equivalent read model if the CLI will surface
  connection status.

### `cli/carbonctl/`
New subcommand group `cli/carbonctl/commands/connect.py`:
- `carbonctl connect runpod --api-key ...` → `POST /integrations/runpod/connect`
- `carbonctl connect status` → `GET /integrations/runpod`
- `carbonctl pods sync` → `POST /integrations/runpod/sync`

Follow existing `commands/submit.py` / `status.py` structure (Typer app,
config from env/`~/.carbonctl/config.toml`/flags, rich table output).

---

## §IND-11. Frontend changes

### New onboarding flow

`frontend/src/routes/onboarding/` (new directory):
- `index.tsx` — choose `account_type` at signup (org vs. individual). For
  `individual`, skip team-invite step entirely.
- `ConnectRunPod.tsx` — API key entry form (react-hook-form + zod), explains
  scope ("read-only — we never start/stop/modify your pods", per §IND-7),
  calls `POST /integrations/runpod/connect`.
- After connect: redirect to `/workloads` showing pod-synced workloads with a
  "syncing..." state until the first `pod_sync` job completes.

### `frontend/src/components/layout/` — modify

Conditional nav based on `tenant.account_type`:
- Individual tenants: hide `/policies` (or show a single simplified default
  policy, no multi-policy management) and any team/invite UI.
- **Do not** hide or simplify `/validation` — mandatory per frontend
  `CLAUDE.md`, regardless of account type.
- `<ModeBanner />` unchanged — still always visible (principle #3 / frontend
  rule).

### `frontend/src/routes/settings/` — modify

Add "Connected accounts" section: shows RunPod link status, last sync time,
manual "Sync now" button, "Disconnect" with confirmation modal (consistent
with existing mode-promotion confirmation modal pattern).

Add "Billing" section (individual tenants only): plan, "Upgrade to Pro"
(Stripe Checkout redirect), "Manage billing" (Stripe portal redirect).

### `frontend/src/lib/api.ts` — modify

Add typed methods for the new endpoints. Types come from regenerated OpenAPI
(`pnpm gen:api`) — run after backend schemas land, per frontend `CLAUDE.md`
("never hand-write API response types").

### Recommendation display — modify

Wherever `Recommendation.explanation` / `source` is rendered (recommendations
inbox, workload detail), handle `source = "hardware_equivalence"` with
slightly different copy: "Based on hardware specs and current pricing/carbon
data — not a model-specific benchmark" + a note that confidence improves once
the workload is classified.

### "Deploy this config" deep link (resolves §IND-0 risk 2)

For pod-synced workloads (`metadata.source = "runpod_pod_sync"`), the
recommendation card gets a secondary action button: "Deploy this config on
RunPod" → opens RunPod's pod-creation console in a new tab with the
recommended GPU type + datacenter pre-filled via query params (verify exact
RunPod console deploy-link param names at implementation time — same
"verify against current API" caveat as §IND-4/§IND-7). Copy makes explicit
this is a **new pod**, not a migration of the existing one — the user moves
their own data and terminates the old pod manually. We make no write call to
RunPod at any point. Provider-agnostic: the deep-link target is derived from
`ExternalAccountLink.provider`, so future providers (Vast.ai etc.) plug in
their own console URL template.

---

## §IND-12. Seed data & docs summary

| File | Change |
|---|---|
| `backend/seed/hardware.json` | Add RunPod consumer/prosumer GPUs (§IND-4) |
| `backend/seed/efficiency_profiles.json` | Add `public_benchmark` rows for new hardware |
| `backend/seed/models.json` | Add sentinel `unidentified-workload` model |
| `backend/seed/regions.csv` | Add RunPod datacenter regions (§IND-5) — **decision needed** |
| `docs/DESIGN.index.md` | Add row for `individualuser.md` in slice map |
| `docs/DESIGN.structure.md` | Add `app/adapters/compute_accounts/`, `app/api/v1/integrations.py`, `app/api/v1/billing.py`, `frontend/src/routes/onboarding/` — **needs explicit approval per "no files outside structure"** |
| `CLAUDE.md` (root) | Add `account_type` to domain vocabulary; add `ExternalAccountLink`, `Subscription` to "every multi-tenant table" reminders |
| `docs/PROGRESS.md` | New step series (§IND-13) |

---

## §IND-13. Build order (proposed steps 16–22)

Each step = one PR, tests-first per root `CLAUDE.md`.

- **16. Schema** — migration `0009_individual_accounts.py`, `AccountType` /
  `ExternalProvider` / etc. enums, `ExternalAccountLink`, `Subscription`,
  sentinel model row. Cross-tenant isolation tests for both new tables.
- **17. RunPod hardware adapter** — `adapters/hardware/runpod.py` + registry
  registration + seed data (§IND-4). Unit tests with mocked GraphQL responses.
- **18. RunPod region/carbon mapping** — resolve the §IND-5 decision, seed
  regions, migration if new `Region` rows need data-migration seeding.
- **19. Hardware-equivalence optimizer path** — `equivalence.py`, confidence
  branch, schema/SDK literal additions (§IND-6). ≥95% coverage (optimizer is
  trust core per backend `CLAUDE.md`).
- **20. Account link + pod sync** — `compute_accounts/` adapter,
  `account_link_service` (incl. `AuditLog` writes for connect/disconnect/
  revoke), `pod_sync_service` (incl. image-name classification heuristic +
  `integration.sync_failed` audit/webhook), `pod_sync_worker` (plan-based
  interval + free-tier 10-pod cap), `integrations.py` API,
  `/catalog/models` sentinel filter. Idempotency tests.
  **Gate: run `/security-review` on `account_link_service.py` and the
  `encrypt_credential`/`decrypt_credential` helpers in `core/security.py`
  before this step is marked done** — first time a third-party API key is
  stored on a user's behalf.
- **21. Billing** — `Subscription` model wiring, `billing_service`, Stripe
  adapter + webhook, `billing.py` API.
- **22. Frontend + CLI** — **Done.** Onboarding flow, settings sections, nav
  conditionals, `carbonctl connect`/`pods sync`, Playwright E2E for the
  connect flow (mocked RunPod API). See `docs/PROGRESS.md` step 22 (22-A
  through 22-G) for the full breakdown. **Deferred:** the "Deploy this
  config" deep link (§IND-11) needs a verified RunPod console deep-link
  URL/param shape — left as a follow-up, same convention as the step-18
  egress-matrix and step-21 Razorpay-renewal notes.

After each step: update `docs/PROGRESS.md`, run the full local check
(`pytest`, `ruff check`, `mypy`, `tsc --noEmit`, `vitest`).

---

## §IND-14. Open questions (resolve before/at the relevant step)

1. **RunPod region granularity** (§IND-5): new `Region` row per RunPod
   datacenter, or map to nearest existing region? Affects migration 18 and
   the carbon-wedge messaging.
2. **Self-serve signup** (§IND-9): does `POST /auth/signup` already exist in
   some form behind the waitlist? Check `app/api/v1/waitlist.py` and
   `app/api/v1/auth.py` before assuming a new endpoint is needed.
3. ~~**`app/adapters/compute_accounts/` as a new top-level adapter
   category**~~ — **Resolved: approved.** Use
   `app/adapters/compute_accounts/`, provider-agnostic (§IND-7).
4. ~~**Free-tier limits**~~ — **Resolved:** `free` = 1 connected account, 10
   tracked pods, 30-min sync; `pro`/`enterprise` = unlimited pods, 5-min sync
   (§IND-8).
5. **RunPod API current shape**: GraphQL vs REST, auth header format, exact
   `gpuTypes`/`myself` query fields, and pod-creation console deep-link query
   params (§IND-11) — verify against current RunPod API/console docs at the
   start of step 17, not from training-data memory.
