# Reporting Methodology

> Authoritative for Step 10. Baseline definition from §2; variance formula from §5.6.

---

## 1. Naive-default baseline

"Reduction" is always measured against the **naive-default baseline**: the `(hardware, region, time, precision)` configuration the customer's existing scheduler or cloud default would have selected without intervention.

- Computed at workload **submission time** and frozen there.
- Stored on every `Recommendation` row alongside the recommendation itself.
- Never recomputed retroactively — the snapshot is the ground truth.
- Provable, auditable, defensible — not counterfactual modeling (§2).

**Fields captured on the baseline:**

| Field | Meaning |
|-------|---------|
| `baseline_hardware_id` | Hardware the customer's scheduler would have chosen |
| `baseline_region` | Region the workload would have run in |
| `baseline_cost_usd` | Estimated cost at baseline config |
| `baseline_co2e_kg` | Estimated CO₂e at baseline config |
| `baseline_latency_ms` | Estimated latency at baseline config |

---

## 2. Savings computation

Savings are the delta between the naive-default baseline and the recommended (or actually executed) configuration.

```
cost_savings_usd   = baseline_cost_usd  - predicted_cost_usd
cost_savings_pct   = cost_savings_usd   / baseline_cost_usd

carbon_savings_kg  = baseline_co2e_kg  - predicted_co2e_kg
carbon_savings_pct = carbon_savings_kg / baseline_co2e_kg
```

**Design targets (§2):**
- ≥ 30% GPU cost reduction vs. naive-default baseline
- ≥ 20% CO₂e reduction per workload vs. naive-default baseline

If the recommendation was not applied (shadow mode or manual rejection), savings are hypothetical and are flagged `realized: false` on every report row.

---

## 3. Variance (predicted-vs-actual)

Computed by the Validation Service (§5.6) when a `WorkloadRun` completes with actual measurements. Positive variance = we under-predicted (actuals worse). Negative variance = we over-predicted (actuals better).

```
variance_carbon  = (actual_co2e    - predicted_co2e)    / predicted_co2e
variance_cost    = (actual_cost    - predicted_cost)    / predicted_cost
variance_latency = (actual_latency - predicted_latency) / predicted_latency
```

**Rolling windows:** 30-day and 90-day, tracked per:
- Tenant (aggregate)
- Workload class
- Model

**Thresholds:**
- Goal: `< 15%` within 90 days of onboarding (§2).
- Auto-demotion trigger: `> 25%` sustained variance (§5.6).

---

## 4. Shadow savings

In `shadow` mode the platform takes no action but records what it would have recommended. Shadow savings are the cumulative sum of `cost_savings_usd` and `carbon_savings_kg` across all shadow-mode workloads in the queried period.

**`GET /reports/shadow-savings` semantics:**
- Period defaults to the full shadow window (up to first 30 days post-activation).
- Returns an aggregate total and a per-workload-class breakdown.
- All rows carry `realized: false`.
- This is the primary POC-closing artifact: "if you had used us, you would have saved $X and Y kg CO₂e."

---

## 5. Summary report (`GET /reports/summary`)

Aggregated over caller-supplied `from` / `to` period.

| Field | Computation |
|-------|-------------|
| `total_workloads` | COUNT of workloads in period |
| `recommendations_issued` | COUNT where result type = `recommendation` |
| `data_requests_issued` | COUNT where result type = `data_request` |
| `total_cost_savings_usd` | SUM `cost_savings_usd` where `realized: true` |
| `total_carbon_savings_kg` | SUM `carbon_savings_kg` where `realized: true` |
| `avg_variance_cost` | 30-day rolling mean of `variance_cost` |
| `avg_variance_carbon` | 30-day rolling mean of `variance_carbon` |
| `sla_compliance_pct` | % workloads where `actual_latency ≤ sla.max_latency` |

---

## 6. Audit export (`POST /reports/export`)

Structured export for ESG audit (CDP, TCFD, EU CSRD). Formats: `json` (default), `csv`, `pdf`.

**Contents:**
- Tenant metadata (id, name, onboarding date, current mode)
- Period covered
- All `Recommendation` rows with their frozen naive-default baselines
- All `ValidationRecord` rows (predicted vs. actual, per metric)
- All `ModeChange` events (full audit trail)
- Aggregate savings and variance summary

**Async flow:** `POST /reports/export` enqueues the job and returns `{"job_id": "..."}`. Poll `GET /reports/exports/{id}` for `status` (`pending` / `running` / `complete` / `failed`) and `download_url`. Completed artifact is stored in S3 with a signed URL valid for 24 hours.
