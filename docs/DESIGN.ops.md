# DESIGN — Observability slice (§6)

> Authoritative excerpt from `DESIGN.md`. Do not read `DESIGN.md` directly.

---

## §6 Platform Observability

We sell understanding; we must understand ourselves. This is non-negotiable infrastructure, not a "nice to have."

| Layer | Tool | What we capture |
|-------|------|-----------------|
| Logging | `structlog` → JSON → log aggregator | Every API request, every solver run, every policy evaluation |
| Tracing | OpenTelemetry → Honeycomb or Grafana Cloud (free tier viable at MVP) | End-to-end span from API submission through optimizer through policy → response |
| Metrics | Prometheus + Grafana | Per-tenant: recommendations generated, applied, suppressed (low confidence), variance distribution, p50/p95 solver latency |
| Errors | Sentry | All unhandled exceptions, with tenant context |

---

## Four custom Prometheus metrics (required)

```
recommendations_generated_total   counter  — labels: tenant_id, workload_class
recommendations_suppressed_total  counter  — labels: tenant_id, reason (low_confidence | policy_violation)
validation_variance               histogram — labels: tenant_id, metric (co2e | cost | latency)
solver_latency_seconds            histogram — labels: workload_class
```

---

## Critical metric

**Predicted-vs-actual variance per tenant per model.** When a customer says "your numbers are wrong," we need data to confirm or refute within 60 seconds. This metric is also the trigger for automatic mode demotion (see §5.6).

---

## Alerting

**Tenant-scoped:** Variance regression on a specific customer triggers an internal alert before they notice.

**Platform-level pages:** Solver latency creep · Carbon-data-feed staleness · Queue backlogs.

---

## Implementation notes

- structlog: JSON output, `request_id` correlation, `tenant_id` auto-attached via middleware.
- OTEL: instrument FastAPI + SQLAlchemy + Redis + workers. OTLP exporter env-configurable.
- Sentry: tenant context middleware injects `tenant_id` on every event.
- Grafana dashboard: ship `infra/grafana/dashboard.json` with the 4 custom metrics pre-wired.
- No `print`, no stdlib `logging` anywhere in the codebase — structlog only.
