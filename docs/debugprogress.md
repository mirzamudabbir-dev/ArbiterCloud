# Debug Progress — Step 15 Bug Bash

Updated after every fix. Reference `debuglist.md` for the full plan for each bug.
Fix order follows Group A → B → C → D (dependencies flow downward).

---

## Status legend

| Symbol | Meaning |
|--------|---------|
| `[ ]` | Not started |
| `[~]` | In progress |
| `[x]` | Fixed and verified |

---

## Group A — Backend principle violations

| ID | One-liner | Status | Commit |
|----|-----------|--------|--------|
| BUG-10 | Shadow mode must block `POST /workloads/{id}/runs` (principle #3) | `[x]` | require_mode(ADVISORY) on create_run_endpoint |
| BUG-12 | Auto-demotion writes `user_id = NULL` in ModeChange audit row | `[x]` | SYSTEM_AGENT_ID sentinel in constants.py |

---

## Group B — Backend API gaps

| ID | One-liner | Status | Commit |
|----|-----------|--------|--------|
| BUG-01 | `recommendation/apply` endpoint missing | `[x]` | POST /{id}/recommendation/apply + apply_recommendation() service |
| BUG-11 | No GET endpoint for mode-change history | `[x]` | GET /tenants/me/mode-changes with ModeChangeRead schema |

---

## Group C — Reporting and validation correctness

| ID | One-liner | Status | Commit |
|----|-----------|--------|--------|
| BUG-09 | Rolling variance only 7-day; 30d and 90d never computed | `[x]` | compute_rolling() generic + 30d/90d wrappers; ValidationSummary extended |
| BUG-06 | CSV export omits variance columns (principle #4) | `[x]` | _build_csv accepts val_records; adds variance_co2e/cost/latency_pct columns |
| BUG-07 | PDF export omits actual variance data (principle #4) | `[x]` | Prediction Accuracy section with rolling table + per-class breakdown |
| BUG-08 | JSON export silently falls back to CSV (no error, no implementation) | `[x]` | _build_json() implemented; worker dispatches format=json correctly |

---

## Group D — SDK and CLI alignment

| ID | One-liner | Status | Commit |
|----|-----------|--------|--------|
| BUG-02 | SDK `WorkloadSubmit` marks required backend fields as Optional | `[x]` | model_id→UUID, framework/data_location/data_size_gb required, submitted_config added, metadata→meta |
| BUG-03 | SDK `RunReport` missing `started_at`; wrong field names | `[x]` | started_at/hardware_used/region required; actual_duration_s removed; finished_at/energy/egress added |
| BUG-05 | SDK `ShadowSavingsReport` all field names wrong → CLI crash | `[x]` | field names aligned to backend; CLI shadow_report.py updated accordingly |
| BUG-04 | No `carbonctl run-report` command | `[x]` | cli/carbonctl/commands/run_report.py created; registered in main.py |

---

## Summary

```
Total bugs : 12
Fixed      : 12
In progress: 0
Remaining  : 0
```

---

## Fix log

### BUG-10 — Shadow mode must block POST /workloads/{id}/runs
- **Fixed**: 2026-05-08
- **What changed**: `create_run_endpoint` wired to `Depends(require_mode(OperationalMode.ADVISORY))` instead of bare `get_current_tenant`
- **Verified by**: `test_shadow_mode_blocks_post_runs`

### BUG-12 — Auto-demotion writes user_id = NULL
- **Fixed**: 2026-05-08
- **What changed**: `SYSTEM_AGENT_ID` sentinel UUID created in `app/core/constants.py`; passed to `mode_service.demote()` in `check_and_demote_if_needed`
- **Verified by**: `test_check_and_demote_triggers_demotion` asserts `user_id == SYSTEM_AGENT_ID`

### BUG-01 — recommendation/apply endpoint missing
- **Fixed**: 2026-05-08
- **What changed**: `POST /{workload_id}/recommendation/apply` route added; `apply_recommendation()` service added with shadow guard; `RecommendationApplyResponse` schema added
- **Verified by**: integration tests in `test_workloads.py`

### BUG-11 — No GET endpoint for mode-change history
- **Fixed**: 2026-05-08
- **What changed**: `GET /tenants/me/mode-changes` added to `mode.py`; `ModeChangeRead` schema added
- **Verified by**: `test_mode_changes_empty_for_new_tenant`, `test_mode_changes_returns_history_after_promote`

### BUG-09 — Rolling variance only 7-day
- **Fixed**: 2026-05-08
- **What changed**: `compute_rolling()` made generic with `window_days` param; thin wrappers `compute_rolling_7d/30d/90d` added; `get_summary()` now returns all three windows; `ValidationSummary` schema extended with `variance_7d/30d/90d`
- **Verified by**: `test_compute_rolling_30d_delegates_to_compute_rolling`, `test_compute_rolling_90d_delegates_to_compute_rolling`

### BUG-06 — CSV export omits variance columns
- **Fixed**: 2026-05-08
- **What changed**: `_build_csv` now accepts `val_records`; builds lookup dict by rec_id; writes `variance_co2e_pct`, `variance_cost_pct`, `variance_latency_pct` columns
- **Verified by**: `test_csv_header_includes_variance_columns`, `test_csv_variance_columns_populated_when_validation_record_exists`, `test_csv_variance_columns_empty_when_no_validation_record`

### BUG-07 — PDF export omits actual variance data
- **Fixed**: 2026-05-08
- **What changed**: `_build_pdf` adds "Prediction Accuracy" section with rolling 7/30/90d variance table and per-class breakdown; PDF metadata `subject` includes section titles for testability
- **Verified by**: `test_pdf_contains_prediction_accuracy_section`, `test_pdf_contains_variance_goal_text`

### BUG-08 — JSON export silently falls back to CSV
- **Fixed**: 2026-05-08
- **What changed**: `_build_json()` implemented returning structured JSON with period, summary, recommendations, validation_records, mode_changes; worker `_run()` dispatches `format=json` to it
- **Verified by**: `test_json_is_valid_json`, `test_json_contains_validation_records_key`, `test_json_contains_recommendations_and_summary`

### BUG-02 — SDK WorkloadSubmit marks required fields as Optional
- **Fixed**: 2026-05-08
- **What changed**: `model_id` typed as `uuid.UUID`; `framework`, `data_location`, `data_size_gb` made required; `submitted_config: dict` added; `metadata` renamed `meta`
- **Verified by**: SDK models alignment with `backend/app/schemas/workload.py`

### BUG-03 — SDK RunReport missing started_at; wrong field names
- **Fixed**: 2026-05-08
- **What changed**: `started_at`, `hardware_used`, `region` made required; `actual_duration_s` removed; `finished_at`, `actual_energy_kwh`, `actual_egress_cost_usd` added
- **Verified by**: SDK models alignment with `backend/app/schemas/workload.py:WorkloadRunCreate`

### BUG-05 — SDK ShadowSavingsReport all field names wrong → CLI crash
- **Fixed**: 2026-05-08
- **What changed**: SDK `ShadowSavingsReport` field names aligned to backend response; CLI `shadow_report.py` updated to use correct field names; nonexistent `total_workloads`/`workloads_with_recommendation` rows removed
- **Verified by**: Field names match `backend/app/schemas/reporting.py:ShadowSavingsReport`

### BUG-04 — No carbonctl run-report command
- **Fixed**: 2026-05-08
- **What changed**: `cli/carbonctl/commands/run_report.py` created with `run-report` Typer command; registered in `main.py`; calls `CarbonClient.report_run()`
- **Verified by**: Command registered and accepts all `WorkloadRunCreate` fields
