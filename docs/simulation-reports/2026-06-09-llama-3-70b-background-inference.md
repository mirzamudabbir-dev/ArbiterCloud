# Simulation Report — llama-3-70b · background_inference

**Date:** 2026-06-09  
**Tenant:** Individual Test (`c09cce30-aa9f-4313-a910-993ac37c76a1`)  
**Workload ID:** `05ef3101-21e6-47be-bfdd-314faa48fa08`  
**Recommendation ID:** `ad7d2f03-1850-42b7-bbe1-767179e0e61d`

---

## Scenario

High-cost inference: largest available model on highest-TDP GPU in the dirtiest grid, with data stored cross-region to maximise egress penalty.

| Field | Value |
|---|---|
| Model | `llama-3-70b` |
| Workload class | `background_inference` |
| Framework | pytorch |
| Duration | 24 h |
| Data size | 200 GB |
| Data location | `us-east-1` |
| Compute region (baseline) | `ap-northeast-1` (470 gCO₂/kWh) |
| Allowed regions | us-east-1, ap-northeast-1, eu-north-1, ca-central-1, us-west-2 |
| SLA max cost | $500.00 |

---

## Naive-Default Baseline

| Metric | Value |
|---|---|
| Hardware | H100-SXM5-80GB (700 W TDP) |
| Region | ap-northeast-1 (470 gCO₂/kWh) — dirtiest in catalog |
| CO₂e | 6.6326 kg |
| Compute cost | $1.4112 |
| Egress cost | **$18.0000** (200 GB × $0.09/GB, us-east-1 → ap-northeast-1) |
| Energy | 14.1120 kWh |
| Confidence | 0.82 |
| Source | model_estimate |

**Total baseline cost: ~$19.41** (egress dominates at 93% of total spend)

---

## Optimizer Recommendation

| Metric | Baseline | Recommended | Savings |
|---|---|---|---|
| Hardware | H100-SXM5-80GB | **NVIDIA L4** | — |
| Region | ap-northeast-1 | **us-east-1** | migrated |
| CO₂e | 6.6326 kg | 0.5778 kg | **−6.0548 kg (−91%)** |
| Cost | $1.4112 | $0.1521 | **−$1.2591 (−89%)** |
| Egress | $18.0000 | **$0.0000** | eliminated |
| Latency | — | 86,400,000 ms | — |
| Confidence | 0.82 | 0.57 | — |

**Explanation:** Run on NVIDIA L4 in us-east-1. Estimated savings: $1.26 cost, 6.055 kg CO₂e vs. submitted config.

**Optimizer reasoning — two moves:**

1. **Region migration to `us-east-1`** (same as data location): eliminated the $18 egress penalty, which was 12× larger than the compute cost and the clear dominant driver. Moving compute to the data region is a zero-hardware-cost optimisation with immediate full egress savings.

2. **Hardware swap H100 → L4** (700 W → 72 W, ~10× TDP reduction): with egress gone, compute cost becomes the residual target. The L4 has a confirmed efficiency profile for mistral-7b and draws far less power; the optimizer matched it at confidence 0.57 (near-match, llama-3-70b not directly profiled on L4).

Confidence 0.57 is above the 0.50 suppression threshold, so a Recommendation was issued rather than a DataRequest.

---

## Prediction Accuracy

| Metric | Predicted | Actual | Variance | Target |
|---|---|---|---|---|
| CO₂e (kg) | 0.5778 | 0.6183 | +7.0% | ✓ < 15% |
| Cost (USD) | $0.1521 | $0.1475 | −3.0% | ✓ < 15% |
| Latency (ms) | 86,400,000 | 89,856,000 | +4.0% | ✓ < 15% |

All metrics within ±15% target. No auto-demotion triggered.

---

## Shadow Savings

Shadow savings show $0 — expected: tenant is already in `advisory` mode (promoted in a prior simulation run).

---

## Validation Summary (rolling windows)

| Window | Records | Mean CO₂e var | Mean Cost var | Mean Lat var |
|---|---|---|---|---|
| 7-day | 3 | +7.0% | −3.0% | +4.0% |
| 30-day | 3 | +7.0% | −3.0% | +4.0% |
| 90-day | 3 | +7.0% | −3.0% | +4.0% |

**Sustained 7-day variance: 5.0% — SAFE** (threshold: 25%)

---

## Notes

- The egress cost ($18.00) was 12× larger than the compute cost ($1.41) — egress penalty dominates whenever data_location ≠ compute region and dataset is large. The optimizer correctly treats egress elimination as the highest-value move.
- A dataset < ~16 GB would make the egress penalty smaller than compute cost, shifting the optimizer's primary lever from region migration to hardware swap.
- Confidence 0.57 reflects a near-match: llama-3-70b has no direct L4 efficiency profile. The optimizer used the mistral-7b + L4 profile as the nearest neighbor.
- Variance injected using standard multipliers: ×1.07 CO₂e, ×0.97 cost, ×1.04 latency.
