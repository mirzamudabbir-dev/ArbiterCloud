# Edge Node Registration Guide

This guide walks an on-prem edge node through the full registration and heartbeat loop so it appears in the optimizer's candidate pool.

---

## Prerequisites

- A running Arbiter platform instance (`BASE_URL`, e.g. `https://api.yourarbiter.com`)
- A tenant **API key** with at least `engineer` role (create one in **Settings → API Keys**)
- Knowledge of each GPU/accelerator installed on this host (vendor, model, count, TDP, FP16 TFLOPS)

---

## Step 1 — Register the node

```bash
curl -X POST "$BASE_URL/api/v1/edge/nodes/register" \
  -H "X-API-Key: $TENANT_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "gpu-rack-01",
    "location": "Building A, Row 3",
    "region_code": "us-east-1",
    "hardware_profile": [
      {
        "vendor": "nvidia",
        "model": "A100-80GB",
        "count": 8,
        "tdp_watts": 400,
        "flops_fp16": 312.0
      }
    ]
  }'
```

**Response (201):**
```json
{
  "node_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "api_key": "arb_edge_<random>"
}
```

> **Important:** Save `node_id` and `api_key`. The raw `api_key` is shown exactly once and cannot be retrieved again.

Store them securely (e.g. environment variables or a secrets manager):

```bash
export ARBITER_NODE_ID="3fa85f64-5717-4562-b3fc-2c963f66afa6"
export ARBITER_NODE_KEY="arb_edge_<random>"
```

The `region_code` must match a `Region.code` in the platform so the locality constraint applies correctly. Use `GET /api/v1/carbon/regions` to list valid codes.

---

## Step 2 — Send heartbeats every 30 seconds

The optimizer marks nodes as candidates only when `status = "online"`. The platform does **not** auto-expire nodes, but you should send a heartbeat loop and set the status to `offline` on shutdown (Step 4).

Example heartbeat payload:

```bash
curl -X POST "$BASE_URL/api/v1/edge/nodes/$ARBITER_NODE_ID/heartbeat" \
  -H "X-API-Key: $TENANT_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "available_capacity_pct": 0.75,
    "current_load_pct": 0.25,
    "active_workload_ids": [],
    "metrics": {
      "power_draw_w": 1800,
      "gpu_temp_c": 68,
      "mem_used_gb": 40
    }
  }'
```

**Fields:**

| Field | Type | Description |
|---|---|---|
| `available_capacity_pct` | float 0–1 | Fraction of GPU capacity currently free |
| `current_load_pct` | float 0–1 | Current utilisation |
| `active_workload_ids` | list[UUID] | Workload IDs currently running on this node |
| `metrics` | object | Arbitrary telemetry (power, temp, memory) |

Recommended heartbeat loop (bash):

```bash
while true; do
  curl -s -X POST "$BASE_URL/api/v1/edge/nodes/$ARBITER_NODE_ID/heartbeat" \
    -H "X-API-Key: $TENANT_API_KEY" \
    -H "Content-Type: application/json" \
    -d "$(python3 -c "
import json, subprocess
# Replace with your own metric collection
print(json.dumps({
  'available_capacity_pct': 0.8,
  'current_load_pct': 0.2,
  'active_workload_ids': [],
  'metrics': {}
}))
")"
  sleep 30
done
```

---

## Step 3 — Verify the node appears in the pool

```bash
curl "$BASE_URL/api/v1/edge/nodes" \
  -H "X-API-Key: $TENANT_API_KEY"
```

The optimizer will include this node as a zero-cost candidate (price_per_hour = 0.0) for workloads whose `allowed_regions` includes the node's `region_code`. Co-located workloads (data source in the same region) receive an additional locality bonus.

---

## Step 4 — Graceful shutdown

Deregister the node before taking it offline so it stops appearing as a candidate:

```bash
curl -X POST "$BASE_URL/api/v1/edge/nodes/$ARBITER_NODE_ID/deregister" \
  -H "X-API-Key: $TENANT_API_KEY"
```

This sets `status = "offline"`. The node's history (heartbeats, assignments) is retained for audit purposes.
