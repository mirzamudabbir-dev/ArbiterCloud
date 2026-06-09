# Build Progress

Latest commit: feat: edge node confidence calibration worker + simulation bug fixes
Current step: complete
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
