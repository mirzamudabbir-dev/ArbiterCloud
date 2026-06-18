# Build Progress

Latest commit: feat: RunPod hardware adapter + bug-bash fixes (step 17)
Current step: 23 complete (all planned steps done)
Blockers: none

### Step 19 — Hardware-equivalence optimizer path (§IND-6)
- New `app/services/optimizer/equivalence.py`: `score_equivalent_hardware()` compares a
  candidate's `flops_class`/memory tier against the workload's current hardware
  (read from `submitted_config["hardware_id"]`). Confidence constants:
  `CONFIDENCE_CLOSE_MATCH=0.6`, `CONFIDENCE_SUBSTITUTE=0.35`,
  `CONFIDENCE_NO_CURRENT_HARDWARE=0.3`. `is_unidentified_workload()` checks
  `Workload.model_id` against the `unidentified-workload` sentinel.
- `app/services/optimizer/confidence.py`: new `check_equivalence_suppression()` —
  below-threshold → `DataRequest(reason="no_model_identified",
  suggested_action="classify_workload")`, distinct from the model-known
  `optimizer_confidence_too_low` / `run_calibration` path.
- `app/services/optimizer/solvers/brute_force.py`: `brute_force_solve(...,
  is_unidentified=...)` skips `EfficiencyProfile`/similarity lookups entirely for
  sentinel-model workloads and scores via hardware equivalence instead. New
  `CandidateSolution.profile_source` field (`"efficiency_profile"` |
  `"hardware_equivalence"`), surfaced in `Recommendation.config["profile_source"]`.
- `app/services/similarity.py`: renamed `_FLOPS_CLASS_RANK` → `FLOPS_CLASS_RANK`;
  `_param_dist` now returns `1.0` (max distance) for non-positive inputs instead of
  crashing on `math.log10(0)` for the sentinel model (`parameter_count=0`).
- `app/services/optimizer/engine.py`: `run_optimization` checks
  `is_unidentified_workload` once and routes to `check_equivalence_suppression` /
  hardware-equivalence scoring accordingly.
- Tests: 35 new (`test_equivalence.py`, `test_brute_force_equivalence.py` — both new
  files; additions to `test_similarity.py`, `test_confidence.py`,
  `test_optimizer_engine.py`, `test_individual_accounts.py`). Full suite: 389 passed.
  `ruff check` and `mypy` clean on all touched files.
- Follow-up bug-bash (coverage + repo-wide lint debt):
  - Added `pytest-cov` to dev deps. New `tests/unit/test_brute_force_solver.py`
    (16 tests, default non-equivalence solver path) plus 4 more tests in
    `test_optimizer_engine.py` (`_load_weights` fallback, policy hard-limit /
    soft-preference paths). `app/services/optimizer/*` + `app/services/similarity.py`
    now at **100% line coverage** (299/299 stmts), exceeding the ≥95% optimizer target.
  - Fixed 3 pre-existing F841 (unused-variable) lint errors in
    `tests/integration/test_policy_endpoints.py`, `tests/integration/test_validation_api.py`,
    `tests/unit/test_observability.py`.
  - Fixed ~58 pre-existing E501 (line-too-long) errors across `app/api/v1/auth.py`,
    `app/main.py`, `app/services/email_service.py`, `scripts/simulate_workload.py`,
    and several integration/unit test files.
  - Fixed 6 mypy errors (post `mypy` 1.10→1.20 / `types-redis` upgrade): removed 4
    stale `# type: ignore[no-any-return]` comments in `app/core/auth.py` (bcrypt/jwt
    stubs now type the return correctly); `app/workers/optimizer_worker.py` —
    annotated `Redis[str]` and replaced `redis.aclose()` with `redis.close()`.
  - Full suite: **409 passed**. `ruff check .` and `mypy app` both clean repo-wide.

### Simulation session (2026-06-09)
Three end-to-end simulations run (mistral-7b training, llama-3-70b high-cost inference, mistral-7b edge inference).
Reports saved to `docs/simulation-reports/`.

#### Bugs found and fixed
- [x] Profiler charged egress for same-region workloads — fixed `profiler.py:_build_profile()`
- [x] N+1 efficiency-profile queries in brute-force solver — pre-computed `profile_cache` dict
- [x] All regions used flat 380 gCO₂/kWh — added `Region.avg_gco2_per_kwh`, migration 0008, solver uses per-region values
- [x] Flat 0.70 utilization heuristic ignoring workload class — `_CLASS_UTILIZATION` dict in both profiler and solver

#### Feature added
- [x] Edge node confidence calibration — `calibration_service.py` aggregates `WorkloadRun` actuals into `EfficiencyProfile` with `source="calibration"`; confidence scales 0.55→0.85 with N runs (3/5/10/20); `calibration_worker.py` (RQ "calibration" queue); `catalog.py` enqueues on job creation; 6 unit tests passing

### Step 14 sub-tasks
- [x] 14-A: integrations/github-action/action.yml — composite action; inputs: workload_file, carbon_threshold_gco2e, api_key, base_url; outputs: predicted_gco2e, check_passed
- [x] 14-B: integrations/github-action/entrypoint.py — run_carbon_gate() + main(); polls recommendation, DataRequest always passes (principle #2), exits 1 on threshold breach
- [x] 14-C: integrations/github-action/tests/ — 4 tests (pass, fail, DataRequest, API error); fixture-workload.yaml; carbon-check-act.yml for local act dry-run
- [x] 14-D: integrations/airflow-provider/carbon_aware_operator.py — CarbonAwareOperator(BaseOperator); on_exceed=fail/skip/warn; polls recommendation with 404 retry; DataRequest always passes
- [x] 14-E: integrations/airflow-provider/tests/ — 5 unit tests with stubbed Airflow + mocked SDK; all 5 passing

### Step 13 sub-tasks
- [x] 13-A: sdk/python/carbon_sdk/models.py — hand-written Pydantic v2 models (WorkloadSubmit, WorkloadResponse, RecommendationResponse, DataRequestResponse, OptimizerResult discriminated union, RunReport, ShadowSavingsReport, CarbonSDKError)
- [x] 13-B: sdk/python/carbon_sdk/client.py — CarbonClient(api_key, base_url) with submit_workload, get_workload, get_recommendation, report_run, shadow_savings_report
- [x] 13-C: cli/carbonctl/ — Typer app with submit, status, shadow-report, report subcommands; config from env/~/.carbonctl/config.toml/flags; rich table output
- [x] 13-D: examples/training-job.yaml — end-to-end smoke target
- [x] 13-E: sdk/python/tests/test_client_integration.py — integration tests (skipped unless CARBONCTL_BASE_URL set)
- [x] 13-F: cli/tests/test_cli_output.py — 4 CLI snapshot tests, all passing

### Step 12 sub-tasks
- [x] 12-A: auth, layout, overview page
- [x] 12-B: workloads list+detail, recommendations inbox, validation page
- [x] 12-C: policies page (YAML editor, dry-run panel), reports page (KPIs, chart, export polling), settings page (mode promotion modal, API key management) + Playwright E2E

## Steps
- [x] 1. Scaffolding
- [x] 2. Data layer
- [x] 3. Auth, tenancy, mode
- [x] 4. Catalog + similarity
- [x] 5. Carbon data service
- [x] 6. Workload + classifier + profiler
- [x] 7. Optimizer + suppression
- [x] 8. Policy engine
- [x] 9. Validation service
- [x] 10. Reporting
- [x] 11. Observability
- [x] 12. Frontend
- [x] 13. SDK + CLI
- [x] 14. Integrations
- [x] 15. E2E + bug bash

## Stakes Features
- [x] Feature 1 — Cross-Hardware Abstraction
- [x] Feature 2 — Intent-Aware Request Routing
- [x] Feature 3 — Green Compute Dashboard
- [x] Feature 4 — Automated Unit Economics Attribution
- [x] Feature 5 — Edge-to-Cloud Orchestration

## Individual-user expansion (`@docs/individualuser.md`)
- [x] 16. Schema — migration `0009_individual_accounts.py`: `Tenant.account_type`
      (+ `AccountType`/`ExternalProvider`/`ExternalLinkStatus`/`SubscriptionStatus`
      enums, `ProfileSource.HARDWARE_EQUIVALENCE`/`CALIBRATION`), new
      `ExternalAccountLink` and `Subscription` models (tenant-scoped, unique
      per `(tenant_id, provider)` / `tenant_id`), sentinel `unidentified-workload`
      model row. Cross-tenant isolation tests in
      `tests/integration/test_individual_accounts.py` (7 passing).
- [x] 17. RunPod hardware adapter — `app/adapters/hardware/runpod.py`: `RunPodHardwareAdapter`
      (live GraphQL, injectable `httpx.AsyncClient` + optional Redis cache, 5-min TTL,
      circuit breaker that opens after 3 consecutive failures for 60s, graceful
      degradation to `[]` on fetch failure or open circuit, debug logging for
      unmapped GPU `displayName`s); registered in `app/deps.py` `get_hardware_registry`
      and `app/workers/optimizer_worker.py`; 6 new GPUs added to `seed/hardware.json` +
      `seed/efficiency_profiles.json`; 8 new unit tests in
      `tests/unit/test_hardware_adapters.py` (22 passing total).
    - Bug-bash (cascaded from fixing the pre-existing `auth.py:60` `UnboundLocalError`
      that was masking nearly the entire integration suite — `invite` referenced before
      assignment when `arbiter_invite_only=False`):
      - `app/api/v1/auth.py`: init `invite = None`; fixed `register()` to assign
        `UserRole.ADMIN` to the founder of a new tenant (was hardcoded `ENGINEER`,
        breaking `test_register_creates_tenant_in_shadow_mode` and the `_admin_token`
        fixture used across `test_invite_and_admin.py`).
      - `app/api/v1/admin.py`: `update_tenant_mode` now writes an `AuditLog` row with
        action `mode.promoted`/`mode.demoted` (was silently missing — only `ModeChange`
        was recorded), fixing `test_admin_tenant_mode_change_audited`.
      - `app/core/enums.py`: added `Architecture.UNKNOWN = "unknown"` — the step-16
        `unidentified-workload` sentinel model row uses `architecture="unknown"`,
        which violated the response schema enum and 500'd `/catalog/models`,
        `/catalog/profiles`, and the calibration job lifecycle endpoint.
      - Net: `tests/integration/` went from 18 failed/5 errors/1 passed (in the
        catalog/mode/reporting files alone, pre-fix) to 117 passed / 3 failed overall.
    - 3 remaining integration failures (newly exposed now that registration works,
      unrelated to step 17/RunPod) — all fixed:
      - `test_mode_enforcement.py::test_demotion_returns_501` — stale test from before
        self-service demotion was implemented; §7 specifies `POST /tenants/me/mode` as
        "promote/demote, admin only, audited" and `mode_service.demote` is fully
        implemented. Replaced with `test_demotion_succeeds_and_is_audited` (asserts 200
        + `ModeChange` history entry).
      - `test_reporting.py::test_export_csv_flow` / `test_export_pdf_flow` — not a code
        bug: the `infra-minio-1` container wasn't running locally, so `upload_bytes`
        hit `ConnectionRefusedError`. Started via
        `docker-compose -f infra/docker-compose.yml up -d minio`.
    - Full suite: `pytest` → 350 passed.
- [x] 18. RunPod region/carbon mapping — resolved §IND-5/§IND-14-1: new
      `Region` row per RunPod datacenter (sharper carbon-wedge messaging).
      Added 13 new regions to `seed/regions.json` and `seed/regions.csv`
      (electricityMaps-style `avg_gco2_per_kwh`, e.g. `ca-montreal-1`=35
      hydro, `oc-australia-1`=660 coal-heavy), `egress_cost_per_gb: {}`
      (falls back to `_DEFAULT_EGRESS_COST_PER_GB` in `locality.py`).
      `RUNPOD_DATACENTER_REGIONS` map + `region_code_for_datacenter()` added
      to `app/adapters/hardware/runpod.py` for steps 19/20 — step 20's
      `app/adapters/compute_accounts/runpod.py` should import this mapping
      rather than redefining it.
      Bug fix: `seed_regions()` never passed `avg_gco2_per_kwh` from
      `regions.json` to `Region(...)`, so new rows silently got the
      `380.0` server_default — fixed in `app/db/seed.py`. 4 new tests
      (2 unit in `test_hardware_adapters.py`, 2 integration in
      `test_individual_accounts.py`); full suite 354 passed.
    - `grid_zone` values use real electricityMaps zone IDs where they exist
      (`SPP`, `CAISO`, `ERCOT`, `PJM`, `SERC`, `TEPCO`, `NEM`, `RO`, `NL`,
      `CZ`, `CA-QC`, `SE-3`), matching the convention of the original 8
      regions (`PJM`, `NWPP`, `IESO`, ...).
    - `avg_gco2_per_kwh` values are approximate annual zone averages
      (Ember / Electricity Maps order-of-magnitude, same round-number style
      as the existing 8 regions from migration 0008) — directionally correct
      (Quebec hydro low, Australia NEM coal-heavy high) but not pulled from a
      live API. Re-verify against the actual source used for 0008 before
      these numbers back customer-facing carbon-savings claims.
    - `egress_cost_per_gb: {}` for all 13 new regions is intentional, not a
      gap: `compute_egress_cost` (`app/services/optimizer/locality.py`)
      falls back to `_DEFAULT_EGRESS_COST_PER_GB = 0.09` for any
      (source, destination) pair not in the table. A full 13×13 (plus
      cross-AWS) egress matrix would be fabricated data with no real RunPod
      pricing behind it — left as a follow-up once real egress pricing is
      sourced, rather than invented now.
- [x] 19. Hardware-equivalence optimizer path
- [x] 20. Account link + pod sync (security-review gate) — §IND-7/8/9:
      - `cryptography` (Fernet) added as a dep; `app/core/security.py` gains
        `encrypt_credential`/`decrypt_credential` (raise `AuthenticationError`
        on `InvalidToken`), keyed by new `Settings.external_credential_key`
        (dev default, same hardcoded-default convention as `secret_key`/
        `jwt_secret_key`).
      - `app/core/observability.py`: `_redact_sensitive_keys` structlog
        processor masks `credential`/`encrypted_credential`/`api_key` keys
        before rendering.
      - `app/adapters/compute_accounts/`: new `ComputeAccountAdapter` ABC
        (`base.py`) + `RunPodComputeAccountAdapter` (`runpod.py`) — read-only
        GraphQL `myself { id, pods {...} }`, circuit breaker (3 failures/60s),
        reuses `region_code_for_datacenter()` from the step-18 hardware
        adapter. `validate_credential` returns the account id (not bool) so
        connect can store `external_account_id` from one call.
      - Migration `0010_workload_external_ref.py`: indexed nullable
        `Workload.external_ref`, the upsert key for pod sync.
      - `app/services/pod_sync_service.py` (`sync_tenant_pods`): upserts
        `Workload`/`WorkloadRun` rows from a tenant's RunPod pods.
        New/updated workloads use `workload_class=background_inference`,
        sentinel `unidentified-workload` model_id, `status=READY` (routes
        into step 19's hardware-equivalence path); GPU displayName →
        `Hardware.model` map populates `submitted_config["hardware_id"]` for
        6 known consumer/prosumer GPUs, else falls back to
        `CONFIDENCE_NO_CURRENT_HARDWARE`. `WorkloadRun` insertion is
        idempotent (elapsed time since `max(link.last_synced_at,
        pod.started_at)`). Free-tier cap: 10 pods, overflow reported as
        `skipped`. Adapter failures set `link.status=ERROR` +
        `AuditLog("integration.sync_failed")` (no credential in payload).
        Known simplification: RunPod's `myself.pods` query doesn't expose the
        container image, so image-based workload classification (§IND-8's
        table) isn't applied yet — left as a follow-up.
      - `app/workers/pod_sync_worker.py` (RQ `"pod_sync"` queue, mirrors
        `calibration_worker.py`) + `app/jobs/pod_sync.py`
        (`enqueue_due_pod_syncs`, APScheduler `interval` job every 5 min,
        reusing the existing scheduler from `app/main.py` rather than adding
        RQ-scheduler — free tier syncs every 30 min, pro/enterprise every
        5 min).
      - `app/services/account_link_service.py`: `connect_runpod` (validates
        key via adapter, encrypts + stores, writes `AuditLog
        "integration.connected"`, enqueues immediate sync),
        `get_runpod_link`, `revoke_runpod` (status→`REVOKED`, credential
        cleared, row kept for audit history, `AuditLog "integration.revoked"`),
        `trigger_sync` (enqueues only, never runs inline).
      - `app/api/v1/integrations.py`: `POST/GET/POST sync/DELETE
        /integrations/runpod*`, registered in `app/api/router.py`; new
        `app/schemas/external_account.py` (`RunPodConnectRequest`,
        `ExternalAccountLinkRead` incl. computed `pod_count`); new
        `get_compute_account_adapter` DI in `app/deps.py`.
      - Tests: 37 new (`test_security.py` +2, `test_observability.py` +1,
        `test_compute_account_adapters.py` 9, `test_pod_sync_service.py` 5,
        `test_pod_sync_worker.py` 3, `test_pod_sync_jobs.py` 5,
        `test_account_link_service.py` 7, `test_integrations_api.py` 5
        integration incl. cross-tenant isolation). Full suite: **446 passed**.
        `ruff check .` and `mypy app` clean.
      - `/security-review` (§IND-13 gate) run on `account_link_service.py`
        and `encrypt_credential`/`decrypt_credential`: **no High/Medium
        findings** — tenant scoping, credential redaction, and crypto usage
        all checked clean.
- [x] 21. Billing — §IND-9/13:
      - Originally implemented against Stripe; **switched to Razorpay**
        because Stripe does not operate as a payment processor in India.
        Full provider replacement (no dual-provider support).
      - `app/adapters/billing/`: `BillingAdapter` ABC (`base.py`,
        `BillingWebhookEvent` frozen dataclass) + `RazorpayBillingAdapter`
        (`razorpay.py`). No SDK dependency — calls Razorpay's REST API
        directly via `httpx.AsyncClient` with Basic-auth (`key_id`/
        `key_secret`), mirroring the circuit-breaker (3 failures/60s) /
        timeout pattern from `adapters/compute_accounts/runpod.py`. Webhook
        signature verification uses Razorpay's documented HMAC-SHA256-over-
        raw-body scheme (header `X-Razorpay-Signature`) via stdlib
        `hmac`/`hashlib`, `hmac.compare_digest`.
      - `app/core/exceptions.py`: `BillingWebhookError` (provider-agnostic)
        falls through to the existing generic `CarbonPlatformError` → 400
        handler, no `main.py` changes needed.
      - New config settings: `razorpay_key_id`, `razorpay_key_secret`,
        `razorpay_webhook_secret`, `razorpay_plan_id_pro` (empty dev
        defaults).
      - Migration `0011_razorpay_billing.py`: renames
        `subscriptions.stripe_customer_id`/`stripe_subscription_id` →
        `razorpay_customer_id`/`razorpay_subscription_id`.
      - **Provider model differences from Stripe** that shaped the design:
        no hosted "Checkout Session" with redirect URLs — instead
        `POST /v1/subscriptions` (`plan_id`, `total_count=120` i.e. 10 years
        of monthly cycles since Razorpay requires a finite count — renewing
        beyond that needs a new subscription, left as a follow-up like step
        18's egress-matrix note — `notes.tenant_id` in place of
        `client_reference_id`, `notify_info.notify_email` in place of
        `customer_email`) returns a `short_url` hosted payment page; no
        customer billing portal — cancellation is a direct
        `POST /v1/subscriptions/:id/cancel` call.
      - `app/services/billing_service.py`: `get_subscription`,
        `create_checkout_session`, `cancel_subscription` (raises
        `NotFoundError` if no `razorpay_subscription_id` yet — replaces
        `create_portal_session`), and `handle_webhook_event` dispatching on
        Razorpay subscription-lifecycle events —
        `subscription.activated` (upserts `Subscription` from
        `notes.tenant_id`, sets `Tenant.plan=PRO`,
        `AuditLog "billing.subscription_activated"`),
        `subscription.charged`/`.pending`/`.halted` (looks up `Subscription`
        by `razorpay_subscription_id`, syncs `status`/`plan`/
        `current_period_end` — `active`→PRO/ACTIVE,
        `pending`/`halted`→FREE/PAST_DUE, `AuditLog
        "billing.subscription_updated"`), `subscription.cancelled`/
        `.completed` (sets `status=CANCELED`, `Tenant.plan=FREE`,
        `AuditLog "billing.subscription_canceled"`). Unknown subscription
        ids / unhandled event types (`authenticated`, `paused`, `resumed`,
        `updated`) are logged and ignored (Razorpay expects 2xx).
      - `app/schemas/billing.py`: `CheckoutSessionResponse`,
        `CancelSubscriptionResponse`, `SubscriptionRead` (field
        `razorpay_customer_id`, defaults to `plan=tenant.plan, status=None`
        when no `Subscription` row exists).
      - `app/api/v1/billing.py`: `POST /billing/checkout-session`,
        `POST /billing/cancel-subscription`, `GET /billing/subscription` (all
        authed), and public `POST /billing/webhook` (raw body +
        `X-Razorpay-Signature` header, `get_unscoped_db` like `waitlist.py`).
        Registered in `app/api/router.py`. New `get_billing_adapter` DI in
        `app/deps.py`.
      - Tests: `test_billing_adapters.py` 10 — checkout session fields
        (`plan_id`, `total_count`, `notes.tenant_id`, `notify_info`),
        `cancel_subscription`, circuit breaker, webhook signature
        verify/reject, event parsing; `test_billing_service.py` 15 — webhook
        event handling for all 6 Razorpay event types, plan/status mapping,
        audit rows, `NotFoundError` paths; `test_billing_api.py` 7
        integration incl. cross-tenant isolation, fake adapter DI override.
        Full suite: **478 passed**. `ruff check .` and `mypy app` clean.
- [x] 22. Frontend + CLI — §IND-9/10/11/13, broken into 22-A…22-G:
      - **22-A** (backend): `RegisterRequest.account_type` (default
        `organization`); `register()` defaults `tenant_name` to the user's
        email and skips the org-invite flow when `account_type=individual`.
        New `GET /tenants/me` → `TenantRead` (incl. `account_type`/`plan`) on
        the tenants router. 6 new tests in `test_individual_accounts.py`
        (signup with/without `account_type`, default fallback, `/tenants/me`
        cross-tenant isolation).
      - **22-B** (SDK): `ExternalAccountLinkRead`, `SubscriptionRead`,
        `CheckoutSessionResponse`, `CancelSubscriptionResponse` added to
        `sdk/python/carbon_sdk/models.py`; `CarbonClient` gains
        `connect_runpod`, `get_runpod_link`, `sync_runpod`, `revoke_runpod`,
        `get_subscription`, `create_checkout_session`,
        `cancel_subscription`, mirroring the existing `_raise_for_error`
        pattern.
      - **22-C** (CLI): new Typer sub-apps `carbonctl connect`
        (`connect runpod --api-key ...`, `connect status`) and
        `carbonctl pods sync`, registered in `cli/carbonctl/main.py`. Follows
        `commands/status.py` for config resolution and rich-table output;
        `connect status` handles the 404 "not connected" case gracefully.
      - **22-D** (frontend types + signup): `SignupPage` gains an
        `account_type` radio (`organization` default / `individual`); when
        `individual`, `tenant_name` becomes optional and the user is routed
        to `/onboarding/connect-runpod` on success instead of `/`. New
        `useTenant()` hook (`['tenant'] → GET /tenants/me`).
        **Deviation from plan**: `frontend/src/types/api.ts` was hand-edited
        rather than regenerated via `pnpm gen:api`. Added `AccountType`,
        `TenantPlan`, `Tenant`, `ExternalAccountLink`, `Subscription`,
        `CheckoutSessionResponse`, `CancelSubscriptionResponse`, plus
        `WorkloadProfile.source` gains `calibration`/`hardware_equivalence`
        and `RecommendationConfig` gains `profile_source?`.
        **Verified `pnpm gen:api` is not currently usable as-is**: tried it
        against the running local backend (which already serves the
        up-to-date OpenAPI spec) — `openapi-typescript` v7 emits a
        `paths`/`components`/`operations` schema-object format, not the
        hand-maintained named-interface format (`Tenant`, `Workload`,
        `Recommendation`, ...) imported across ~30 frontend files. Adopting
        the generated format would be a repo-wide rewrite, not a drift-fix —
        left as a separate follow-up (either pin/configure
        `openapi-typescript` for named-type output, or keep hand-maintaining
        `api.ts` and drop `gen:api` from the docs).
      - **22-E** (onboarding flow): new `frontend/src/routes/onboarding/`
        (`ConnectRunPod.tsx` + `index.tsx`) — single-field (RunPod API key)
        react-hook-form/zod form, copy explains the read-only scope (§IND-7);
        "Skip for now" link. Both paths navigate to `/workloads`. Registered
        as a top-level `/onboarding/connect-runpod` route inside
        `RequireAuth` but outside `AppLayout` (no sidebar yet).
      - **22-F** (Settings + nav + recommendation copy):
        `SettingsPage` gains a **Connected accounts** section
        (`GET /integrations/runpod`; 404 → "Connect RunPod" CTA linking to
        the onboarding route; connected → status/`pod_count`/
        `last_synced_at`, "Sync now", and "Disconnect" via new
        `DisconnectRunPodModal.tsx`) and a **Billing** section, rendered only
        for `account_type === 'individual'`
        (`GET /billing/subscription`; free plan → "Upgrade to Pro"
        → `POST /billing/checkout-session` →
        `window.location.href = checkout_url`; pro plan → "Cancel
        subscription" with an inline confirm step). `Sidebar` hides
        `/policies` for individual tenants (`/validation` stays, per
        frontend `CLAUDE.md`). `WorkloadDetailPage` `SOURCE_LABELS`/
        `SOURCE_DOT` gain `calibration`/`hardware_equivalence`.
        `RecommendationPanel` shows an explanatory note when
        `config.profile_source === 'hardware_equivalence'` ("based on
        hardware specs ... not a model-specific benchmark").
      - **22-G** (E2E + docs): `frontend/e2e/onboarding.spec.ts` (individual
        signup → `/onboarding/connect-runpod` → connect or skip →
        `/workloads`) and `frontend/e2e/settings-individual.spec.ts`
        (individual tenant: `/policies` hidden from nav, Connected Accounts +
        Billing sections render, disconnect confirmation modal flow) — both
        with mocked RunPod/billing/tenant APIs via `page.route`.
      - **Deferred follow-up** (same convention as the step-18 egress-matrix
        and step-21 Razorpay-renewal notes): the "Deploy this config on
        RunPod" deep link (§IND-11) is not built — it needs a verified RunPod
        console deep-link URL/param shape, which hasn't been confirmed.
      - Verification: backend `pytest` 482 passed, `ruff check .`/`mypy app`
        clean; `sdk/python/tests` and `cli/tests` passing; frontend
        `pnpm typecheck` clean (strict, no `any`); `pnpm vitest run` — 71
        passed / 23 pre-existing failures unrelated to this change (verified
        via `git stash` diff, zero new regressions, 3 new tests fixed);
        4/4 new Playwright E2E tests passing against a local dev server.
- [x] 23. Full system documentation — new `docs/SYSTEM_OVERVIEW.md`:
      standalone explanation of the AI Carbon Optimization Platform covering
      both the technical architecture (data model, services, optimizer, APIs,
      adapters, workers, frontend, SDK/CLI/integrations, deployment) and a
      plain-language end-to-end walkthrough (workload submission → profiling
      → optimization → recommendation/DataRequest → mode-gated action →
      validation → policies → reporting → billing), including the individual
      user/RunPod expansion and stakes Features 1–5. Compiled from the current
      codebase structure (models, services, routers, adapters, workers,
      frontend routes, enums, migrations) rather than the original design
      docs, since the build has evolved beyond them (e.g. Razorpay not
      Stripe, hand-maintained `api.ts`). Lists the same deferred follow-ups
      already tracked in `docs/individualuser.md` (deploy-deep-link, egress
      matrix, Razorpay renewal, image-based pod classification, `gen:api`).
