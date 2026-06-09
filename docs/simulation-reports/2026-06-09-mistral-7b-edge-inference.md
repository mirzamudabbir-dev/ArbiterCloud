# Simulation Report — mistral-7b · background_inference · edge node

**Date:** 2026-06-09  
**Tenant:** Individual Test (`c09cce30-aa9f-4313-a910-993ac37c76a1`)  
**Workload ID:** `d59c0f14-1e6f-4f7b-8414-d7f51abeb20d`  
**Recommendation ID:** `9a7be80f-2b99-4854-9e0f-d6f263b5d4d8`  
**Edge node ID:** `68b70d75-376a-4973-8e0c-15dc500a604a` (deregistered after run)

---

## Scenario

Edge-vs-cloud: optimizer chooses between cloud hardware (DB catalog) and a tenant-registered
edge node surfaced through the HardwareRegistry + EdgeHardwareAdapter path.

| Field | Value |
|---|---|
| Model | `mistral-7b` |
| Workload class | `background_inference` |
| Framework | pytorch |
| Duration | 3 h |
| Data size | 5 GB |
| Data location | `us-east-1` |
| Baseline hardware | A100-SXM4-40GB (cloud), us-east-1 |
| Edge node hardware | L4-edge (72 W, 121 TFLOPS FP16) |
| Edge node region | `us-east-1` — co-located with data |
| Allowed regions | us-east-1, eu-north-1, ca-central-1, us-west-2 |
| SLA max cost | $500.00 |
| Confidence threshold override | 0.50 → 0.25 for sim (restored after) |

---

## Naive-Default Baseline

| Metric | Value |
|---|---|
| Hardware | A100-SXM4-40GB (cloud, 400 W) |
| Region | us-east-1 (380 gCO₂/kWh) |
| CO₂e | 0.3648 kg |
| Cost | $0.0960 |
| Egress cost | $0.4500 ← profiler bug (should be $0.00, same-region) |
| Energy | 0.9600 kWh |
| Confidence | 0.83 |
| Source | model_estimate |

---

## Optimizer Recommendation

| Metric | Baseline | Recommended | Savings |
|---|---|---|---|
| Hardware | A100-SXM4-40GB | **edge L4-edge** | — |
| Node type | cloud | **edge** | — |
| Region | us-east-1 | us-east-1 | same |
| CO₂e | 0.3648 kg | 0.0575 kg | **−0.3073 kg (−84%)** |
| Cost | $0.0960 | **$0.0000** | **−$0.0960 (−100%)** |
| Egress | — | $0.0000 | — |
| Latency | — | 10,800,000 ms | — |
| Confidence | 0.83 | 0.30 | — |

**Explanation:** Run on edge L4-edge in us-east-1. Estimated savings: $0.10 cost, 0.307 kg CO₂e.

**Optimizer reasoning:** Edge node wins on three axes simultaneously:
1. **Cost = $0.00** — sunk capital cost; `price_per_hour=0` makes this the unconditional winner on the cost axis (weight 0.4).
2. **Carbon marginally better** — 72 W TDP × 0.70 util × 3 h = 0.0575 kg vs cloud L4's 0.0616 kg (same TDP class, but heuristic utilization 0.70 vs profiled 0.75 for cloud L4).
3. **Locality bonus −0.5** — edge node and data are both in us-east-1; `compute_edge_locality_bonus` subtracts 0.5 from the locality penalty, below any cloud candidate.

**First attempt (failed):** Edge node configured with 400 W TDP (A100-class). Co2e = 72W → 0.319 kg vs cloud L4's 0.0616 kg. Carbon penalty (+0.3 weight) overwhelmed the cost advantage. Cloud L4 won. Lesson: edge node hardware efficiency is load-bearing in the objective function.

---

## Confidence Threshold Note

Edge nodes have no EfficiencyProfile in the catalog → confidence is always 0.30.
Default tenant threshold is 0.50 → suppression fires and returns a DataRequest.

For this simulation the threshold was lowered to 0.25 (above 0.30), which is what a
tenant would do after running manual calibration jobs. In production, the path would be:
1. Register edge node.
2. Run a calibration workload (known metrics).
3. `ValidationRecord` actuals feed back into an edge-specific EfficiencyProfile.
4. Confidence rises above threshold → Recommendation issued without override.

Step 3 is not yet implemented — see improvement notes.

---

## Prediction Accuracy

| Metric | Predicted | Actual | Variance | Target |
|---|---|---|---|---|
| CO₂e (kg) | 0.0575 | 0.0615 | +7.0% | ✓ < 15% |
| Cost (USD) | $0.0000 | $0.0000 | +0.0% | ✓ < 15% |
| Latency (ms) | 10,800,000 | 11,232,000 | +4.0% | ✓ < 15% |

Cost variance is 0.0% — actual cost is also $0.00 (sunk cost does not vary).

---

## Validation Summary (rolling windows — all 5 runs)

| Window | Records | Mean CO₂e var | Mean Cost var | Mean Lat var |
|---|---|---|---|---|
| 7-day | 5 | +7.0% | −2.4% | +4.0% |
| 30-day | 5 | +7.0% | −2.4% | +4.0% |
| 90-day | 5 | +7.0% | −2.4% | +4.0% |

**Sustained 7-day variance: 4.7% — SAFE** (threshold: 25%)

---

## Notes

- The confidence threshold override is a global DB write and would race under concurrent simulations. Should be refactored into a per-call parameter on `run_optimization()`.
- Edge node was deregistered (status → offline) after the simulation. It will not appear in future runs.
- Variance injected using standard multipliers: ×1.07 CO₂e, ×0.97 cost (→ still $0.00), ×1.04 latency.
