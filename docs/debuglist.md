# Debug Plan — Step 15 Bug Bash

All 12 bugs from `BUGS.md`. Fix order is deliberate:
- Group A first: backend principle-violation one-liners (unblock CI)
- Group B: backend API gaps (unblock the UI + audit trail)
- Group C: reporting/validation correctness (unblock ESG exports)
- Group D: SDK/CLI last (backend must be stable before aligning SDK to it)

Within each group, later bugs may depend on earlier ones — follow order.

---

## Group A — Backend principle violations (quick wins)

### BUG-10 · Shadow mode must block run creation (principle #3)

**Files**
- `backend/app/api/v1/workloads.py` — add mode guard to `create_run_endpoint`
- `backend/app/deps.py` — verify `require_mode()` dep exists (or create it)
- `backend/tests/integration/test_mode_enforcement.py` — add test

**Reproduce**
1. Register tenant (shadow by default).
2. Submit workload → `POST /api/v1/workloads`.
3. `POST /api/v1/workloads/{id}/runs` with valid body.
4. Observe: returns 201 — shadow mode did not block it.

**Fix steps**
1. Confirm `require_mode` dependency exists in `backend/app/deps.py`. If missing, implement it: reads `tenant.operational_mode`; raises 403 `ModeViolationError` if mode is below the required level.
2. In `workloads.py` `create_run_endpoint` (line ~121), replace `tenant: Tenant = Depends(get_current_tenant)` with `tenant: Tenant = Depends(require_mode(OperationalMode.ADVISORY))`.
3. Write test: shadow tenant → POST /runs → assert 403 with `code: mode_violation`.
4. Write test: advisory tenant → POST /runs → assert 201.
5. Run `pytest backend/tests/integration/test_mode_enforcement.py -xvs`.

**Done when** shadow tenant receives 403 on POST /runs; advisory tenant receives 201.

---

### BUG-12 · Auto-demotion writes user_id = NULL (audit trail gap)

**Files**
- `backend/app/services/validation_service.py` — pass sentinel UUID on demote call
- `backend/app/core/constants.py` (create if absent) — define `SYSTEM_AGENT_ID`
- `backend/tests/unit/test_validation_service.py` — assert user_id is not None on auto-demotion

**Reproduce**
1. Create enough ValidationRecords with variance > 25%.
2. Trigger `check_and_demote_if_needed()`.
3. Query ModeChange table — `user_id` is NULL.

**Fix steps**
1. Define `SYSTEM_AGENT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")` in `backend/app/core/constants.py`.
2. In `validation_service.py` at the `mode_service.demote()` call (~line 174–183), add `user_id=SYSTEM_AGENT_ID`.
3. Add/update unit test: assert `mode_change.user_id == SYSTEM_AGENT_ID` after auto-demotion.
4. Run `pytest backend/tests/unit/test_validation_service.py -xvs`.

**Done when** auto-demotion `ModeChange` row has `user_id = 00000000-0000-0000-0000-000000000001`.

---

## Group B — Backend API gaps

### BUG-01 · `recommendation/apply` endpoint missing

**Files**
- `backend/app/api/v1/workloads.py` — add `POST /{workload_id}/recommendation/apply`
- `backend/app/services/workload_service.py` — add `apply_recommendation()`
- `backend/app/schemas/workload.py` — add `RecommendationApplyResponse` schema
- `backend/tests/integration/test_workload_endpoints.py` — add apply tests

**Reproduce**
1. Submit workload → get Recommendation back.
2. `POST /api/v1/workloads/{id}/recommendation/apply`.
3. Observe: 404 Not Found.

**Fix steps**
1. Add `RecommendationApplyResponse` schema with fields: `workload_id`, `recommendation_id`, `applied_at`, `mode`.
2. In `workload_service.py`, add `apply_recommendation(workload_id, tenant, db)`:
   a. Fetch active Recommendation for workload (404 if none).
   b. If `tenant.operational_mode == shadow`, raise `ModeViolationError` ("shadow mode: apply is read-only").
   c. Set `workload.status = WorkloadStatus.APPLYING` (or equivalent).
   d. Persist and return response.
3. Wire the route in `workloads.py`:
   ```
   POST /{workload_id}/recommendation/apply
   Depends: get_current_user, require_mode(OperationalMode.ADVISORY)
   ```
4. Write test: advisory tenant → apply → 200 with `recommendation_id`.
5. Write test: shadow tenant → apply → 403 `mode_violation`.
6. Write test: no active recommendation → 404.
7. Run `pytest backend/tests/integration/test_workload_endpoints.py -xvs`.

**Done when** advisory tenant can apply; shadow tenant is blocked; no-recommendation case is 404.

---

### BUG-11 · No GET endpoint for mode-change history

**Files**
- `backend/app/api/v1/mode.py` — add `GET /tenants/me/mode-changes`
- `backend/app/schemas/mode.py` (or equivalent) — add `ModeChangeRead` schema if absent
- `backend/tests/integration/test_mode_enforcement.py` — add history listing test

**Reproduce**
1. Admin promotes tenant shadow → advisory.
2. `GET /api/v1/tenants/me/mode-changes`.
3. Observe: 404 Not Found.

**Fix steps**
1. Confirm `ModeChangeRead` schema exists; add it if not (fields: `id`, `from_mode`, `to_mode`, `triggered_by`, `user_id`, `reason`, `created_at`).
2. In `mode.py`, add:
   ```
   GET /tenants/me/mode-changes
   Depends: get_current_user, get_current_tenant
   Query params: limit (default 50), offset (default 0)
   Returns: list[ModeChangeRead]
   ```
   Query: `select(ModeChange).where(ModeChange.tenant_id == tenant.id).order_by(desc(ModeChange.created_at)).limit(limit).offset(offset)`.
3. Write test: promote once → GET history → assert 1 record with correct `from_mode`/`to_mode`.
4. Write test: non-admin can also read their own history (read-only; no admin gate needed).
5. Run `pytest backend/tests/integration/test_mode_enforcement.py -xvs`.

**Done when** GET returns list of audit records in reverse-chronological order.

---

## Group C — Reporting and validation correctness

### BUG-09 · Rolling variance only 7-day; 30d and 90d missing

**Files**
- `backend/app/services/validation_service.py` — generalise `compute_rolling_7d()` to accept a window; add 30d and 90d helpers
- `backend/app/api/v1/validation.py` (or reporting) — expose 30d/90d metrics in the response
- `backend/tests/unit/test_validation_service.py` — add 30d/90d computation tests

**Reproduce**
1. Inspect the validation summary API response — no 30d or 90d fields present.
2. Inspect `validation_service.py:25` — `_ROLLING_WINDOW_DAYS = 7`.

**Fix steps**
1. Rename `compute_rolling_7d()` → `compute_rolling(window_days: int)` and replace the hardcoded 7 with the parameter.
2. Add module-level constants `_WINDOW_7 = 7`, `_WINDOW_30 = 30`, `_WINDOW_90 = 90`.
3. Update callers to use `compute_rolling(_WINDOW_7)` (no behaviour change for existing 7d).
4. Add `compute_rolling_30d()` and `compute_rolling_90d()` thin wrappers calling `compute_rolling(30)` / `compute_rolling(90)`.
5. Expose all three windows in the validation summary API response schema: `variance_7d`, `variance_30d`, `variance_90d` per metric.
6. Write unit tests: seed 45 ValidationRecords spanning 45 days; assert 90d mean includes all, 30d mean excludes first 15, 7d mean excludes first 38.
7. Run `pytest backend/tests/unit/test_validation_service.py -xvs`.

**Done when** summary endpoint returns `variance_7d`, `variance_30d`, `variance_90d` fields.

---

### BUG-06 · CSV export omits variance columns (principle #4)

**Files**
- `backend/app/workers/reporting_worker.py` — add variance columns to CSV writer (~lines 119–146)
- `backend/tests/unit/test_reporting_worker.py` — assert variance columns present

**Reproduce**
1. Trigger `POST /reports/export` with `format: csv`.
2. Download and open the CSV — no `variance_co2e`, `variance_cost`, `variance_latency` columns.

**Fix steps**
1. In the CSV field list (~line 119), add: `"variance_co2e_pct"`, `"variance_cost_pct"`, `"variance_latency_pct"`.
2. In the row-building loop, look up the `ValidationRecord` for each recommendation (join or dict lookup from pre-fetched records). Write the variance values (multiply by 100 for percent; write empty string if no validation record exists yet).
3. Pre-fetch validation records for the report period at the top of `_build_csv()` to avoid N+1 queries.
4. Write unit test: build CSV from fixture data that includes validation records; assert all three variance column headers and at least one non-empty value row.
5. Run `pytest backend/tests/unit/test_reporting_worker.py -xvs`.

**Done when** downloaded CSV contains `variance_co2e_pct`, `variance_cost_pct`, `variance_latency_pct` columns with values.

---

### BUG-07 · PDF export omits actual variance data (principle #4)

**Files**
- `backend/app/workers/reporting_worker.py` — add variance section to `_build_pdf()` (~lines 190–248)
- `backend/tests/unit/test_reporting_worker.py` — assert variance section present in PDF bytes

**Reproduce**
1. Trigger `POST /reports/export` with `format: pdf`.
2. Download and open the PDF — summary page shows cost/carbon savings only; no variance metrics.

**Fix steps**
1. After the existing summary table (~line 207), add a "Prediction Accuracy" section to the PDF.
2. Section contents:
   - Table: metric | 7-day mean variance | 30-day mean variance | 90-day mean variance (one row each for CO₂e, cost, latency).
   - Table: workload class | mean variance CO₂e | mean variance cost (per-class breakdown).
   - One-line callout: "Variance goal: < 15% within 90 days of onboarding."
3. Source the data from the validation records already fetched in `_build_pdf()`.
4. Write unit test: build PDF bytes from fixture; assert b"Prediction Accuracy" (or equivalent section heading) in output.
5. Run `pytest backend/tests/unit/test_reporting_worker.py -xvs`.

**Done when** PDF summary page contains a "Prediction Accuracy" section with actual mean variance values.

---

### BUG-08 · JSON export silently serves CSV

**Files**
- `backend/app/workers/reporting_worker.py` — implement `_build_json()` or reject format at schema level (~lines 83–93)
- `backend/app/schemas/reporting.py` — change `format` literal if rejecting, or leave as-is if implementing
- `backend/tests/unit/test_reporting_worker.py` — test JSON path

**Reproduce**
1. `POST /reports/export` with `{"format": "json"}`.
2. Poll until complete, download artifact.
3. File is CSV content despite JSON format requested — no error raised.

**Fix steps**
1. Implement `_build_json()` in `reporting_worker.py`:
   - Return a JSON object with keys: `period`, `summary` (cost/carbon savings, record counts), `recommendations` (list), `validation_records` (list with variance fields), `mode_changes` (list).
   - Use `json.dumps()` with `default=str` for datetime/UUID serialisation.
   - Upload as `Content-Type: application/json` to S3.
2. In the worker dispatch (~line 93), add `elif export.format == "json": key = await _build_json(...)`.
3. Write unit test: invoke worker with format="json"; assert returned bytes are valid JSON and contain `"validation_records"` key.
4. Run `pytest backend/tests/unit/test_reporting_worker.py -xvs`.

**Done when** format="json" returns valid JSON with validation variance data; format="csv" still returns CSV.

---

## Group D — SDK and CLI alignment

> Fix Group A–C first. SDK must match the backend's stable contracts.

### BUG-02 · SDK `WorkloadSubmit` wrong optional/missing fields

**Files**
- `sdk/python/carbon_sdk/models.py` — fix `WorkloadSubmit` (lines 15–33)
- `sdk/python/tests/test_client_integration.py` — update test fixture
- `cli/tests/test_cli_output.py` — update submit fixture if affected

**Reproduce**
1. `client.submit_workload(name="test", workload_class="training", model_id="abc")` — omits required fields.
2. Backend returns 422 Unprocessable Entity.
3. SDK does not catch this; user sees a cryptic HTTP error.

**Fix steps**
1. In `WorkloadSubmit`:
   - Make `data_location: str` required (remove `| None = None`).
   - Make `data_size_gb: float` required.
   - Make `framework: str` required.
   - Add `submitted_config: dict[str, object]` as required field.
   - Change `model_id: str` → `model_id: uuid.UUID` (or keep as `str` and document that backend accepts string UUIDs — verify backend coercion).
   - Rename `metadata` → `meta` to match backend field name.
2. Update `examples/training-job.yaml` to include `framework` and `submitted_config`.
3. Update integration test fixture to include all required fields.
4. Run `pytest sdk/python/tests/ -xvs` (skipped unless `CARBONCTL_BASE_URL` set — run locally against stack).
5. Run `ruff check sdk/` and `mypy sdk/`.

**Done when** `WorkloadSubmit` requires all backend-required fields; `ruff` and `mypy` pass clean.

---

### BUG-03 · SDK `RunReport` missing `started_at`, wrong field names

**Files**
- `sdk/python/carbon_sdk/models.py` — fix `RunReport` (lines 92–100)
- `sdk/python/carbon_sdk/client.py` — verify `report_run()` passes all fields
- `sdk/python/tests/test_client_integration.py` — update test

**Reproduce**
1. `client.report_run(workload_id=..., actual_co2e_kg=0.5, actual_cost_usd=1.0, actual_duration_s=300, hardware_id="h100")`.
2. Backend returns 422 — `started_at` missing, `hardware_used` missing.

**Fix steps**
1. In `RunReport`:
   - Add `started_at: datetime` as required field.
   - Add `finished_at: datetime | None = None`.
   - Remove `actual_duration_s` (no backend equivalent).
   - Rename `hardware_id: str | None` → `hardware_used: str` (required).
   - Make `region: str` required (remove `| None = None`).
   - Remove `notes` field (not in backend schema).
   - Add `actual_energy_kwh: float | None = None`.
   - Add `actual_egress_cost_usd: float | None = None`.
2. Update `client.report_run()` signature to accept `started_at`, `finished_at`, `hardware_used`, `region`.
3. Update integration test fixture.
4. Run `pytest sdk/python/tests/ -xvs` and `mypy sdk/`.

**Done when** `report_run()` sends a payload that the backend accepts with 201.

---

### BUG-05 · SDK `ShadowSavingsReport` field names wrong → CLI crash

**Files**
- `sdk/python/carbon_sdk/models.py` — fix `ShadowSavingsReport` (lines 102–110)
- `cli/carbonctl/commands/shadow_report.py` — fix field references (lines 40–42)
- `cli/tests/test_cli_output.py` — update snapshot

**Reproduce**
1. `carbonctl shadow-report` against a live stack.
2. Observe `AttributeError: 'ShadowSavingsReport' object has no attribute 'period_from'`.

**Fix steps**
1. In `ShadowSavingsReport`, align all field names to backend:
   - `period_from` → `shadow_period_from: datetime`
   - `period_to` → `shadow_period_to: datetime | None`
   - `estimated_co2e_savings_kg` → `total_carbon_savings_kg: float`
   - `estimated_cost_savings_usd` → `total_cost_savings_usd: float`
   - Remove `total_workloads` and `workloads_with_recommendation` (backend does not send them).
   - Add `by_class: list[dict[str, object]]` to match backend `ShadowSavingsByClass` list.
2. In `shadow_report.py` (lines 40–42), update all field references to match the corrected model.
3. Update CLI snapshot test with the corrected field names.
4. Run `pytest cli/tests/test_cli_output.py -xvs`.

**Done when** `carbonctl shadow-report` renders without `AttributeError` and shows correct field values.

---

### BUG-04 · No `carbonctl run-report` command

**Files**
- `cli/carbonctl/commands/run_report.py` — create new file
- `cli/carbonctl/main.py` (or `app.py`) — register new command
- `cli/tests/test_cli_output.py` — add snapshot test

**Reproduce**
1. Complete a run via the SDK.
2. Try `carbonctl run-report --workload-id <id> ...` — command not found.

**Fix steps**
1. Create `cli/carbonctl/commands/run_report.py` with Typer command `run-report`:
   - Required options: `--workload-id`, `--hardware-used`, `--region`, `--started-at` (ISO datetime string).
   - Optional: `--finished-at`, `--actual-co2e-kg`, `--actual-cost-usd`, `--actual-latency-ms`, `--actual-energy-kwh`.
   - Parse `started_at` / `finished_at` as `datetime.fromisoformat()`.
   - Call `client.report_run(...)` with `RunReport` model (now fixed by BUG-03).
   - Print confirmation table with run ID, workload ID, and submitted metrics using `rich`.
2. Register the command in `main.py`: `app.add_typer(run_report_app, name="run-report")` (or add as a command).
3. Write snapshot test: mock `client.report_run()` returning a fixture `WorkloadRunRead`; assert `carbonctl run-report --workload-id ... --hardware-used h100 --region us-east-1 --started-at 2026-01-01T00:00:00` exits 0 and prints the run ID.
4. Run `pytest cli/tests/ -xvs`.

**Done when** `carbonctl run-report --help` shows all options; mocked test exits 0 and renders correctly.

---

## Verification checklist (run after all bugs fixed)

```bash
# Backend
cd backend
pytest -x --tb=short
ruff check .
mypy app

# SDK
cd sdk/python
pytest -x --tb=short
mypy carbon_sdk

# CLI
cd cli
pytest -x --tb=short

# Full stack smoke (requires running stack)
carbonctl submit ./examples/training-job.yaml
carbonctl status <workload_id>
carbonctl shadow-report
carbonctl run-report --workload-id <id> --hardware-used h100 --region us-east-1 --started-at $(date -u +%Y-%m-%dT%H:%M:%S)
```
