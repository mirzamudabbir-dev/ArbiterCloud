# Build Progress

Latest commit: fix: step 15 bug bash complete — all 12 bugs resolved
Current step: complete
Blockers: none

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
- [ ] Feature 5 — Edge-to-Cloud Orchestration
