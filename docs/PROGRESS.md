# Build Progress

Latest commit: feat: RunPod hardware adapter + bug-bash fixes (step 17)
Current step: 18 complete, 19 next
Blockers: none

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
- [ ] 19. Hardware-equivalence optimizer path
- [ ] 20. Account link + pod sync (security-review gate)
- [ ] 21. Billing
- [ ] 22. Frontend + CLI
