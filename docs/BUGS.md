# Bug Bash — Step 15

Discovered during E2E flow walk (2026-05-08). Each bug references the exact file(s) to touch.
Fix order: critical (principle violations) → flow-breaking → schema drift → gaps.

---

## Flow 1 — Engineer golden path

**BUG-01** `POST /api/v1/workloads/{id}/recommendation/apply` does not exist — there is no server-side endpoint to apply a recommendation; the apply button in the frontend and the SDK have no backend to call.
- Missing: any route in `backend/app/api/v1/workloads.py`; no `apply_recommendation()` in the workload service; no mode guard (shadow must reject).

**BUG-02** SDK `WorkloadSubmit` marks `data_location`, `data_size_gb`, and `framework` as `Optional` but the backend `WorkloadCreate` schema requires all three; `submitted_config` is required by the backend but absent from the SDK model entirely; `model_id` is typed `str` in the SDK but `uuid.UUID` in the backend.
- `sdk/python/carbon_sdk/models.py:15-33` vs `backend/app/schemas/workload.py:9-19`

**BUG-03** SDK `RunReport` is missing the required `started_at: datetime` field entirely; `actual_duration_s` has no backend counterpart; `hardware_id` is optional in SDK but backend requires `hardware_used`; `region` is optional in SDK but required by backend.
- `sdk/python/carbon_sdk/models.py:92-100` vs `backend/app/schemas/workload.py:73-83`

**BUG-04** `carbonctl report` is a shadow-savings report command, not a run-metrics command — there is no CLI command that calls `CarbonClient.report_run()`; the engineer golden path has no CLI equivalent for the final step.
- `cli/carbonctl/commands/report.py` (wrong purpose); missing `cli/carbonctl/commands/run_report.py`

**BUG-05** SDK `ShadowSavingsReport` field names do not match the backend response: `period_from` → `shadow_period_from`, `period_to` → `shadow_period_to`, `estimated_co2e_savings_kg` → `total_carbon_savings_kg`, `estimated_cost_savings_usd` → `total_cost_savings_usd`; fields `total_workloads` and `workloads_with_recommendation` do not exist in the backend response at all. `carbonctl shadow-report` crashes at runtime with `AttributeError`.
- `sdk/python/carbon_sdk/models.py:102-110` vs `backend/app/schemas/reporting.py:28-33`; `cli/carbonctl/commands/shadow_report.py:40-42`

---

## Flow 2 — DataRequest path

No bugs. Confidence suppression, tenant-configurable threshold, `suggested_action` population, and resubmit-to-Recommendation path all verified correct.

---

## Flow 3 — EU residency policy

No bugs. Policy hard-limit filter runs before optimizer ranking; region `IN`/`NOT_IN` operators exclude candidates cleanly; all-filtered case returns DataRequest with `reason=policy_hard_limit`.

---

## Flow 4 — ESG officer: validation page + PDF export

**BUG-06** CSV export omits all variance columns — `variance_co2e`, `variance_cost`, `variance_latency` are never written to the CSV writer. Violates principle #4 (variance must be visible; cannot be hidden behind a flag or excluded from exports).
- `backend/app/workers/reporting_worker.py:119-146`

**BUG-07** PDF export summary contains only a static methodology paragraph describing the variance formula; it does not include actual variance values, rolling means, or a breakdown by workload class or model. Violates principle #4.
- `backend/app/workers/reporting_worker.py:190-248`

**BUG-08** JSON export format is accepted in the schema (`format: Literal["json","csv","pdf"]`) but `_build_json()` is never implemented; the worker silently serves a CSV file when `format="json"` is requested, with no error returned to the caller.
- `backend/app/workers/reporting_worker.py:83-93`; `backend/app/schemas/reporting.py:37`

**BUG-09** Validation rolling-window is hardcoded to 7 days (`_ROLLING_WINDOW_DAYS = 7`); the design requires 30-day and 90-day aggregations for the transparency dashboard and the variance goal (< 15% within 90 days). No 30d or 90d metrics are computed or exposed via API.
- `backend/app/services/validation_service.py:25` (constant); all callers at lines 119, 128, 200, 233, 270

---

## Flow 5 — Admin: mode promotion + audit trail

**BUG-10** Shadow mode does not block `POST /api/v1/workloads/{id}/runs` — a tenant in shadow mode can successfully record a run (implying real execution took place), violating §3 ("takes no action"). No mode guard exists on the create-run endpoint.
- `backend/app/api/v1/workloads.py:115-124` (no `Depends(require_mode(...))`)

**BUG-11** There is no `GET` endpoint for mode-change history — `ModeChange` audit rows are written correctly but no API route exposes them. Admins cannot inspect the audit trail via the API or UI.
- Missing route in `backend/app/api/v1/mode.py` (only `GET /tenants/me/mode` for current mode exists)

---

## Flow 6 — Variance regression → auto-demotion

**BUG-12** Auto-demotion writes `user_id = NULL` to the `ModeChange` audit record — `check_and_demote_if_needed()` calls `mode_service.demote()` without passing a `user_id`; the parameter defaults to `None`. System-initiated demotions must carry a sentinel system UUID so the audit trail is unambiguous.
- `backend/app/services/validation_service.py:174-183`; `mode_service.demote()` signature at `backend/app/services/mode_service.py:54`

---

## Index

| ID | Severity | Flow | One-liner |
|----|----------|------|-----------|
| BUG-01 | Critical | 1 | `recommendation/apply` endpoint missing |
| BUG-02 | Critical | 1 | SDK `WorkloadSubmit` wrong optional/missing fields |
| BUG-03 | Critical | 1 | SDK `RunReport` missing `started_at`, wrong field names |
| BUG-04 | Major | 1 | No `carbonctl run-report` command |
| BUG-05 | Critical | 1 | SDK `ShadowSavingsReport` all field names wrong → CLI crash |
| BUG-06 | Critical | 4 | CSV export omits variance columns (principle #4) |
| BUG-07 | Critical | 4 | PDF export omits actual variance data (principle #4) |
| BUG-08 | Major | 4 | JSON export silently serves CSV |
| BUG-09 | Major | 4 | Rolling variance only 7-day; missing 30d/90d |
| BUG-10 | Critical | 5 | Shadow mode doesn't block run creation (principle #3) |
| BUG-11 | Major | 5 | No GET endpoint for mode-change audit history |
| BUG-12 | Major | 6 | Auto-demotion `user_id = NULL` in ModeChange |
