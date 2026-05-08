# Build Progress

Latest commit: feat: step 13 complete — Python SDK and carbonctl CLI
Current step: 14
Blockers: none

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
- [ ] 14. Integrations
- [ ] 15. E2E + bug bash
