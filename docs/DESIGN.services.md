# DESIGN — Services slice (§5)

> Authoritative excerpt from `DESIGN.md`. Do not read `DESIGN.md` directly.

---

## §5.1 Workload Profiler

**Inputs:** job metadata (model, framework, batch size, data size, source region, expected duration), runtime telemetry (optional).

**Outputs:** energy estimate (kWh), CO₂e estimate (kg), cost estimate ($), confidence score.

**Estimation strategy (in order):**
1. **Telemetry-based** (`source: telemetry`) — actual power draw × duration from DCGM, CloudWatch, or our agent. Confidence: 0.9–1.0.
2. **Catalog lookup** (`source: model_estimate`) — `(model, hardware)` efficiency profile × utilization assumption. Confidence: 0.6–0.85.
3. **Architectural similarity** (`source: similarity_estimate`) — interpolate from nearest neighbor in catalog by parameter count + architecture family. Confidence: 0.4–0.6.
4. **Fallback default** (`source: fallback`) — vendor TDP × utilization heuristic. Confidence: 0.2–0.4.

**Suppression rule.** If confidence < 0.5 (configurable per-tenant), the optimizer **does not produce a recommendation**. Instead it returns a `data_request` response telling the customer exactly what telemetry would unblock the recommendation. Direct expression of design principle #2.

---

## §5.2 Workload Classification

Workloads are classified at submission time. Class determines which dimensions the optimizer is allowed to vary and how aggressively.

| Class | Temporal flexibility | Region flexibility | Hardware flexibility | Notes |
|-------|---------------------|--------------------|--------------------|-------|
| `latency_critical_inference` | None | Within latency budget only | Within latency budget only | User-facing serving |
| `background_inference` | High (hours) | Full (subject to data locality) | High | Batch scoring, embeddings, async |
| `training` | High (hours-to-day) | Limited by data gravity | High | Largest carbon/cost wins live here |
| `fine_tuning` | Medium (hours) | Limited by data gravity | High | Often interactive — be conservative |
| `eval_experiment` | Very high | Full | Full | Often interruptible; aggressive optimization |

Customers can override the classification per workload.

---

## §5.3 Model-Hardware Catalog

The catalog is the heart of the estimation pipeline. Public benchmarks cover ~30% of real-world `(model, hardware)` combinations — the long tail is the hard problem.

**Four-layer seeding strategy:**

1. **Layer A — Seed (public data).** MLCommons benchmarks, NVIDIA/AMD datasheets, peer-reviewed measurement studies. Imported as JSON fixtures with provenance metadata. Refreshed quarterly.

2. **Layer B — Similarity inference.** When a tenant submits a workload whose `(model, hardware)` pair is not in the catalog, the system computes the nearest neighbor by:
   - Architecture family match (transformer, CNN, MoE, etc.)
   - Parameter count proximity (log-distance)
   - Precision compatibility
   - Hardware FLOPS class match

   The neighbor's profile is used with a confidence penalty proportional to the distance.

3. **Layer C — Calibration jobs.** When confidence is too low and the workload is large/repeating, the system offers to run a calibration job: a short instrumented run on the candidate hardware that measures actual throughput and power draw. Results are written back to the catalog as a measured profile.

4. **Layer D — Federated telemetry (post-MVP, opt-in).** Privacy-preserving aggregation: customer A's measured profiles improve customer B's recommendations without exposing workload identity. Differentially-private profile updates. Strictly opt-in, audited, no PII leakage. Off by default.

**Confidence accounting.** Every stored profile carries `confidence_floor` and `last_validated_at`. Profiles older than 6 months degrade in confidence automatically.

---

## §5.4 Carbon Data Service

**MVP:** static CSV per region (annual average gCO₂/kWh).
**v2:** WattTime (primary) + Electricity Maps (fallback). 5-min cache TTL. Marginal emissions preferred over average.
**v3:** 24h forecast for batch scheduling.

Adapter pattern — single internal interface, multiple provider implementations. Region-to-grid-zone mapping is explicit and customer-overrideable.

---

## §5.5 Optimization Engine

**Objective function (MVP):**

```
minimize:   w_cost     * normalized_cost
          + w_carbon   * normalized_co2e
          + w_egress   * normalized_egress_cost
          + w_locality * locality_penalty

subject to: latency  <= sla.max_latency
            cost     <= sla.max_cost
            accuracy >= sla.min_accuracy
            region   IN allowed_regions      (data residency — hard constraint)
            confidence >= tenant.confidence_threshold
```

**Data locality term (principle #5 expressed as code):**
- **Egress cost** — moving training data between regions may cost more than the entire energy bill. The optimizer estimates egress (data size × egress $/GB) and includes it in the cost objective.
- **Locality penalty / hard constraint** — data residency requirements (GDPR, HIPAA-equivalent, contractual). A region outside `allowed_regions` is excluded entirely (hard constraint, not penalized).

The optimizer must know `data_location` and `data_size_gb` from the Workload record.

**Solver progression:**
- **MVP:** Brute-force search over candidate `(hardware, region, time)` tuples; rank by weighted objective subject to SLA filter.
- **v2:** Constrained MILP via `pulp` or `ortools` for portfolio scheduling.

**Output contract.** Every recommendation includes:
- Chosen configuration
- Predicted CO₂e, cost, latency, egress cost
- Confidence score
- 2–3 next-best alternatives (counterfactuals)
- Human-readable explanation string
- The naive-default baseline used for the savings number

If confidence < threshold → response is a `DataRequest`, not a `Recommendation`.

---

## §5.6 Validation Service

This service makes principle #4 real. Runs continuously.

**Inputs:** completed `WorkloadRun` records with actual measurements.

**Action:** matches each run to its originating `Recommendation`; computes per-metric variance:
```
variance_carbon  = (actual_co2e   - predicted_co2e)   / predicted_co2e
variance_cost    = (actual_cost   - predicted_cost)   / predicted_cost
variance_latency = (actual_latency - predicted_latency) / predicted_latency
```

**Outputs:**
- `ValidationRecord` per run (persisted)
- Rolling 30/90-day variance metrics per tenant, per workload class, per model
- Triggers: if variance > 25% sustained → automatic mode demotion (autonomous → gated → advisory)
- Public per-tenant transparency dashboard panel showing the variance distribution

The variance dashboard is shown in the customer UI **whether they ask for it or not**. Hiding it would violate principle #4.

---

## §5.7 Policy Engine

**Rule format:** declarative YAML/JSON.
```yaml
- name: max_carbon_per_request
  scope: inference
  hard_limit:
    metric: gco2e_per_request
    operator: "<="
    value: 80
- name: prefer_renewables
  soft_preference:
    weight: 0.3
    expression: "grid_intensity < 200"
- name: data_residency_eu
  hard_limit:
    metric: region.country
    operator: "IN"
    value: ["DE", "FR", "IE", "NL"]
```
**Evaluation order:** hard limits first (block if violated), then soft preferences modify optimizer scoring. Policies also gate which operational mode is allowed for which workload classes.

---

## §5.8 Dashboard (frontend)

**Pages:** Overview · Workloads · Recommendations · Validation · Policies · Reports · Settings.

The **Validation page** is unique to this product and a key principle-#4 surface — it shows the customer how often we are right, broken down by class and model. Most competitors hide this; we lead with it.

Real-time updates via Server-Sent Events (SSE). Charts: Recharts. State: TanStack Query.

---

## §5.9 API / CI Integrations

- **Python SDK** — wraps REST API; idiomatic for ML pipelines.
- **CLI** — `carbonctl submit ./job.yaml`, `carbonctl status <job_id>`, `carbonctl shadow-report`.
- **GitHub Action** — fail PR if predicted carbon/cost exceeds threshold.
- **Kubeflow / Airflow operators** — pre-step that consults optimizer before kicking off training.
