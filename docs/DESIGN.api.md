# DESIGN — API endpoints slice (§7)

> Authoritative excerpt from `DESIGN.md`. Do not read `DESIGN.md` directly.

---

## §7 API Endpoints

Base: `/api/v1`. All endpoints require `Authorization: Bearer <jwt>` or `X-API-Key`.

### Auth
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/auth/login` | Email + password → JWT |
| POST | `/auth/refresh` | Refresh token → new JWT |
| POST | `/auth/api-keys` | Create programmatic API key |

### Workloads
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/workloads` | Submit workload for analysis/optimization |
| GET | `/workloads` | List workloads (paginated, filterable by class/status) |
| GET | `/workloads/{id}` | Get workload detail + current status |
| GET | `/workloads/{id}/recommendation` | Get optimizer output (or `data_request` if low confidence) |
| POST | `/workloads/{id}/execute` | Apply recommendation (allowed only in advisory+ mode) |
| POST | `/workloads/{id}/runs` | Report actual run outcome (used by agents/integrations) |
| DELETE | `/workloads/{id}` | Cancel pending workload |

### Mode & validation
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/tenants/me/mode` | Get current mode and policy-class overrides |
| POST | `/tenants/me/mode` | Promote/demote mode (admin only, audited) |
| GET | `/validation/summary` | Tenant-wide predicted-vs-actual variance |
| GET | `/validation/by-class` | Variance broken down by workload class |
| GET | `/validation/by-model` | Variance broken down by model |

### Catalog
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/catalog/models` | List supported models |
| GET | `/catalog/hardware` | List supported hardware |
| GET | `/catalog/profiles` | Query efficiency profiles |
| POST | `/catalog/calibration-jobs` | Request a calibration run for an unmeasured pair |
| GET | `/catalog/calibration-jobs/{id}` | Calibration status |

### Carbon data
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/carbon/intensity?region=&at=` | Current/historical grid intensity |
| GET | `/carbon/forecast?region=&hours=` | Forward-looking forecast (v2) |
| GET | `/carbon/regions` | Supported regions |

### Policies
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/policies` | List tenant policies |
| POST | `/policies` | Create policy |
| PUT | `/policies/{id}` | Update policy |
| DELETE | `/policies/{id}` | Delete policy |
| POST | `/policies/{id}/dry-run` | Test policy against historical workloads |

### Reports
| Method | Path | Purpose |
|--------|------|---------|
| GET | `/reports/summary?from=&to=` | Aggregate metrics for period |
| GET | `/reports/shadow-savings` | Hypothetical savings while in shadow mode |
| POST | `/reports/export` | Generate audit export (returns job_id) |
| GET | `/reports/exports/{id}` | Download generated export |

### Webhooks
| Method | Path | Purpose |
|--------|------|---------|
| POST | `/webhooks` | Register webhook URL |
| Event types | | `workload.completed`, `recommendation.ready`, `data_request.issued`, `policy.violation`, `mode.changed`, `validation.regression` |

---

## Response contracts

**Recommendation response** (when confidence ≥ threshold):
```json
{
  "type": "recommendation",
  "id": "...",
  "rank": 1,
  "config": { "hardware_id": "...", "region": "us-east-1", "scheduled_at": null, "precision": "bf16" },
  "predicted_co2e_kg": 0.42,
  "predicted_cost_usd": 3.10,
  "predicted_egress_cost_usd": 0.08,
  "predicted_latency_ms": 12000,
  "confidence": 0.82,
  "explanation": "A100-80GB in us-east-1 saves 31% cost vs naive default...",
  "naive_default_baseline": { ... },
  "counterfactual_alternatives": [ ... ]
}
```

**DataRequest response** (when confidence < threshold):
```json
{
  "type": "data_request",
  "id": "...",
  "reason": "no_catalog_match",
  "suggested_action": "run_calibration",
  "blocking_recommendation": true
}
```

**Error format:** RFC 7807 `application/problem+json`:
```json
{
  "type": "https://...",
  "title": "Forbidden",
  "status": 403,
  "detail": "Operation not permitted in shadow mode",
  "code": "shadow_mode_restriction"
}
```
