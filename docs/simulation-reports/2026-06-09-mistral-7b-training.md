# Simulation Report — mistral-7b · training

**Date:** 2026-06-09  
**Tenant:** Individual Test (`c09cce30-aa9f-4313-a910-993ac37c76a1`)  
**Workload ID:** `a2877795-1edf-4a3d-9e43-66a3e7dc390c`  
**Recommendation ID:** `af83f957-89cc-4406-86ec-3166a79f9354`

---

## Scenario

| Field | Value |
|---|---|
| Model | `mistral-7b` |
| Workload class | `training` |
| Framework | pytorch |
| Duration | 6 h |
| Data size | 8 GB |
| Data location | `us-east-1` |
| Allowed regions | us-east-1, eu-west-1, eu-north-1, ca-central-1, us-west-2 |
| SLA max cost | $500.00 |

---

## Naive-Default Baseline

| Metric | Value |
|---|---|
| Hardware | A100-SXM4-40GB |
| Region | us-east-1 (380 gCO₂/kWh) |
| CO₂e | 0.7296 kg |
| Cost | $0.1920 |
| Egress cost | $0.7200 |
| Energy | 1.9200 kWh |
| Confidence | 0.83 |
| Source | model_estimate |

---

## Optimizer Recommendation

| Metric | Baseline | Recommended | Savings |
|---|---|---|---|
| Hardware | A100-SXM4-40GB | **NVIDIA L4** | — |
| Region | us-east-1 | us-east-1 | stayed |
| CO₂e | 0.7296 kg | 0.1231 kg | **−0.6065 kg (−83%)** |
| Cost | $0.1920 | $0.0324 | **−$0.1596 (−83%)** |
| Egress | — | $0.0000 | — |
| Latency | — | 21,600,000 ms | — |
| Confidence | 0.83 | 0.75 | — |

**Explanation:** Run on NVIDIA L4 in us-east-1. Estimated savings: $0.16 cost, 0.606 kg CO₂e vs. submitted config.

**Optimizer reasoning:** Dataset (8 GB) incurs a $0.72 egress penalty to reach eu-north-1 or ca-central-1, making region migration uneconomical. The optimizer stayed in us-east-1 and substituted the 400 W A100-SXM4-40GB with the 72 W L4 — a 5.5× TDP reduction that drove 83% savings on both carbon and cost.

---

## Prediction Accuracy

| Metric | Predicted | Actual | Variance | Target |
|---|---|---|---|---|
| CO₂e (kg) | 0.1231 | 0.1317 | +7.0% | ✓ < 15% |
| Cost (USD) | $0.0324 | $0.0314 | −3.0% | ✓ < 15% |
| Latency (ms) | 21,600,000 | 22,464,000 | +4.0% | ✓ < 15% |

All metrics within ±15% target. No auto-demotion triggered.

---

## Shadow Savings

Shadow savings show $0 — expected artifact: tenant was already in `advisory` mode when this simulation ran (promoted in a prior run), so no shadow-period recommendations were captured for this workload.

---

## Validation Summary (rolling windows)

| Window | Records | Mean CO₂e var | Mean Cost var | Mean Lat var |
|---|---|---|---|---|
| 7-day | 2 | +7.0% | −3.0% | +4.0% |
| 30-day | 2 | +7.0% | −3.0% | +4.0% |
| 90-day | 2 | +7.0% | −3.0% | +4.0% |

**Sustained 7-day variance: 5.0% — SAFE** (threshold: 25%)

---

## Notes

- The L4 is the only hardware in the catalog with a confirmed efficiency profile for mistral-7b (int8 precision). The optimizer matched it at confidence 0.75, above the 0.50 suppression threshold.
- Egress penalty ($0.09/GB fallback rate) was the binding constraint that kept the workload in `us-east-1` rather than migrating to eu-north-1 (40 gCO₂/kWh). A dataset below ~3 GB would tip the balance toward region migration.
- Variance injected using standard multipliers: ×1.07 CO₂e, ×0.97 cost, ×1.04 latency.
