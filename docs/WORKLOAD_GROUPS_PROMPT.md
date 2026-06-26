# Arbiter — Workload Groups + Portfolio Scheduling (v2)
## Claude Code Build Prompt

> This builds the v2 feature explicitly deferred in DESIGN.md section 5.5:
> "v2: Constrained MILP via pulp or ortools for portfolio scheduling
> (multiple workloads optimized jointly)."
> It also introduces the WorkloadGroup concept needed for sharded /
> fragmented training jobs (data-parallel, model-parallel, pipeline-parallel)
> submitted as one logical unit.

---

## Priming

Read these files before writing any code:
- CLAUDE.md
- docs/DESIGN.md (sections 5.5, 8 — Optimization Engine, Data Models)
- docs/DESIGN.index.md
- backend/app/models/workload.py
- backend/app/services/optimizer/engine.py
- backend/app/services/optimizer/solvers/brute_force.py
- backend/app/services/optimizer/scoring.py
- backend/app/services/optimizer/locality.py
- backend/app/api/v1/workloads.py
- backend/app/schemas/workload.py
- backend/app/schemas/recommendation.py

Confirm you have read all files. Summarise in 5 lines:
- How the current single-workload brute-force solver works
- How Recommendation is currently generated per workload
- What changes are needed to support joint optimization across
  a group of workloads sharing a resource pool

No code yet. Wait for confirmation before proceeding.

---

## Context — why this feature exists

A single fine-tuning or training job is sometimes sharded across multiple
GPU instances — data-parallel, model-parallel, or pipeline-parallel splits.
Today, Arbiter treats every workload submission independently: each gets
its own profile, recommendation, and validation record. This breaks down
for sharded jobs, where:

- All shards must be co-located (same region, often same cluster) for
  fast interconnect — recommending shard 1 in `us-east-1` and shard 3 in
  `eu-west-2` is physically wrong
- The shards should be optimized jointly against a shared resource pool
  and shared SLA, not independently
- The customer thinks of it as ONE job, not N unrelated submissions

This feature adds a `WorkloadGroup` concept and a constrained MILP solver
that optimizes grouped workloads jointly, while leaving the existing
single-workload brute-force path completely untouched for ungrouped jobs.

---

## Part 1 — Backend: Data Model

### Files to create

```
backend/app/models/workload_group.py
backend/app/schemas/workload_group.py
backend/app/services/optimizer/solvers/milp.py
backend/app/db/migrations/XXX_add_workload_groups.py
```

### Files to extend

```
backend/app/models/workload.py              # Add group_id FK, shard_index
backend/app/schemas/workload.py              # Add group_id, shard_index fields
backend/app/api/v1/workloads.py              # Add group submission endpoint
backend/app/services/optimizer/engine.py     # Route grouped workloads to MILP solver
backend/app/services/workload_service.py     # Handle group creation/validation
```

### Spec

**`workload_group.py` ORM model:**
```python
class WorkloadGroup:
    id: UUID
    tenant_id: UUID
    name: str
    sharding_strategy: Literal[
        "data_parallel",
        "model_parallel",
        "pipeline_parallel",
        "hybrid",
    ]
    shard_count: int                    # expected number of shards
    co_location_required: bool          # default True — same region/cluster
    shared_sla: JSONB                   # {max_cost_usd, max_latency_ms, min_accuracy}
                                         # applies to the GROUP, not individual shards
    status: Literal[
        "collecting",                   # waiting for all shards to be submitted
        "ready",                        # all shards submitted, ready to optimize
        "optimizing",
        "recommended",
        "running",
        "completed",
        "failed",
        "data_requested",
    ]
    group_confidence: float | None      # aggregate confidence across shards
    created_at: datetime
    updated_at: datetime
```

**Extend `Workload` model:**
```python
class Workload:
    # ... existing fields ...
    group_id: UUID | None               # FK to WorkloadGroup, null for standalone
    shard_index: int | None             # 0-indexed position within the group
```

**Migration:**
- Create `workload_groups` table
- Add `group_id` and `shard_index` columns to `workloads` table
- Index on `workloads(group_id, shard_index)`
- Index on `workload_groups(tenant_id, status)`

---

## Part 2 — Backend: Group Submission API

### Spec for `workloads.py` extension

**New endpoint:**

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/workload-groups` | Submit a full group in one call (all shards at once) |
| GET | `/workload-groups/{id}` | Get group detail + all shard workloads |
| GET | `/workload-groups/{id}/recommendation` | Get joint group recommendation |
| POST | `/workload-groups/{id}/execute` | Apply group recommendation (advisory+ mode) |
| DELETE | `/workload-groups/{id}` | Cancel a pending group |

**`POST /workload-groups` request shape:**
```json
{
  "name": "llama-3-70b-finetune-sharded",
  "sharding_strategy": "data_parallel",
  "shared_sla": {
    "max_cost_usd": 1200,
    "max_latency_ms": null,
    "min_accuracy": 0.92
  },
  "co_location_required": true,
  "shards": [
    {
      "shard_index": 0,
      "model_id": "...",
      "framework": "pytorch",
      "data_location": "us-east-1",
      "data_size_gb": 40,
      "workload_class": "training"
    },
    {
      "shard_index": 1,
      "model_id": "...",
      "framework": "pytorch",
      "data_location": "us-east-1",
      "data_size_gb": 40,
      "workload_class": "training"
    }
  ]
}
```

Behaviour:
- Creates one `WorkloadGroup` and N `Workload` rows in a single transaction
- Each shard workload is profiled individually first (existing profiler logic,
  unchanged)
- Group `status` starts as `"collecting"`, moves to `"ready"` once all shards
  are profiled successfully
- If any shard's profile confidence is below threshold, the group status
  becomes `"data_requested"` and a `DataRequest` is returned for that shard
  specifically — the whole group blocks on the lowest-confidence shard
- `group_confidence` is the minimum confidence across all shard profiles
  (the group is only as confident as its weakest shard)

---

## Part 3 — Backend: MILP Portfolio Solver

### Files to create

```
backend/app/services/optimizer/solvers/milp.py
```

### Dependencies

Add `pulp` to `backend/pyproject.toml`. Use PuLP, not OR-Tools, for the
initial implementation — simpler API, pure Python, no external solver
binary required for small problem sizes.

### Spec

**`milp.py`:**

```python
def solve_group(
    group: WorkloadGroup,
    shards: list[Workload],
    candidate_hardware: list[HardwareUnit],
    candidate_regions: list[str],
) -> GroupRecommendation:
    """
    Jointly optimizes all shards in a group against a shared objective,
    subject to the co-location constraint.
    """
```

**Problem formulation:**

- **Decision variables:** for each candidate `(hardware, region)` pair,
  a binary variable indicating whether the ENTIRE group is assigned to
  that pair (co-location constraint enforced by construction — there is
  one decision per group, not per shard, when `co_location_required=True`)
- **Objective:** minimize the SAME weighted function as the existing
  brute-force solver (`w_cost * normalized_cost + w_carbon * normalized_co2e
  + w_egress * normalized_egress_cost + w_locality * locality_penalty`),
  but summed across all shards for the chosen configuration
- **Constraints:**
  - `total_cost <= shared_sla.max_cost_usd`
  - `total_latency <= shared_sla.max_latency_ms` (if set)
  - `min(shard_accuracy) >= shared_sla.min_accuracy`
  - `region IN allowed_regions` for every shard (intersection across shards)
  - `group_confidence >= tenant.confidence_threshold`
  - hardware capacity: `shard_count <= available_units(hardware, region)`
- **If `co_location_required=False`:** relax to per-shard hardware/region
  choice (closer to running brute-force solver N times), still optimized
  jointly for total cost/carbon via the shared objective, but allow
  different regions per shard. This path is simpler — implement
  co-located case first, this is a stretch goal.

**Output — `GroupRecommendation`:**
```python
class GroupRecommendation:
    id: UUID
    group_id: UUID
    config: JSONB                  # {hardware_id, region, precision, scheduled_at}
                                    # applies to ALL shards if co-located
    per_shard_configs: JSONB | None # only populated if co_location_required=False
    predicted_total_cost_usd: float
    predicted_total_co2e_kg: float
    predicted_total_egress_cost_usd: float
    confidence: float
    explanation: str               # must explain the co-location reasoning
    naive_default_baseline: JSONB  # sum of what each shard would have cost
                                    # independently under naive default
    counterfactual_alternatives: JSONB
    generated_at: datetime
```

**Fallback rule:**
If PuLP cannot find a feasible solution within the constraints
(infeasible problem — e.g. SLA too tight, no region satisfies all
shards' residency requirements), return a `DataRequest` with
`reason: "group_infeasible"` and a clear explanation of which
constraint could not be satisfied. Never silently fall back to
the brute-force single-workload solver for a grouped submission —
that would violate the co-location guarantee.

**Suppression rule (same principle as MVP):**
If `group_confidence < tenant.confidence_threshold`, do not produce a
`GroupRecommendation`. Return `DataRequest` identifying which shard(s)
are below threshold and what would unblock them — same pattern as
single-workload suppression.

---

## Part 4 — Backend: Engine Routing

### Spec for `engine.py` extension

```python
async def optimize(workload_id: UUID | None = None,
                    group_id: UUID | None = None) -> Recommendation | GroupRecommendation:
    """
    Routes to the correct solver based on whether this is a
    standalone workload or part of a group.
    """
    if group_id is not None:
        group = await get_workload_group(group_id)
        shards = await get_group_shards(group_id)
        return await milp.solve_group(group, shards, ...)
    else:
        workload = await get_workload(workload_id)
        return await brute_force.solve(workload, ...)
```

This is additive — the existing single-workload path through
`brute_force.py` is completely unchanged. Do not modify
`brute_force.py` in this build.

---

## Part 5 — Frontend: Group Submission + Display

### Files to create

```
frontend/src/routes/workload-groups/
    index.tsx                      # Groups list page
    [id].tsx                       # Group detail page
    GroupShardTable.tsx            # Table of shards within a group
    GroupRecommendationPanel.tsx   # Joint recommendation display
```

### Files to extend

```
frontend/src/App.tsx                          # Add /workload-groups routes
frontend/src/components/layout/Sidebar.tsx    # Add nav link
```

### Spec

**`index.tsx`:**
- Table of groups: name, sharding strategy badge, shard count, status badge,
  group confidence, created date
- "New Group" button → opens a form (or links to a dedicated submission
  flow — keep simple, can be a JSON paste for v1 of this UI)
- Click row → `/workload-groups/{id}`

**`[id].tsx`:**
- Header: group name, sharding strategy, co-location badge (Yes/No),
  status badge
- `GroupShardTable` — one row per shard: shard index, model, status,
  individual confidence, individual profile estimate
- `GroupRecommendationPanel` — shows the joint recommendation:
  - Single hardware/region/precision config (if co-located)
  - Total predicted cost and CO₂e (summed across shards)
  - Naive-default baseline comparison
  - Explanation text — must surface the co-location reasoning
  - If `DataRequest` returned instead — show which shard is blocking
    and the suggested action, same pattern as existing DataRequest UI

Follow `docs/brand/COMPONENT_LANGUAGE.md` exactly for all styling —
status badges, tables, panels per the existing design tokens.

---

## Build order

1. WorkloadGroup model + migration
2. Extend Workload model with group_id/shard_index
3. Group submission service logic + confidence aggregation
4. `POST /workload-groups` endpoint
5. MILP solver — co-located case only
6. Engine routing (group_id vs workload_id)
7. Remaining group endpoints (GET, execute, delete)
8. Frontend groups list page
9. Frontend group detail page + shard table
10. Frontend recommendation panel

Stop after step 6 and confirm the MILP solver produces a correct
recommendation against a test fixture before continuing to remaining
endpoints and frontend.

---

## Tests required

```
backend/tests/unit/test_milp_solver.py
backend/tests/unit/test_workload_group_service.py
backend/tests/integration/test_workload_group_api.py
```

- Unit: MILP solver returns correct config for a simple 2-shard,
  3-candidate-region fixture with known optimal answer
- Unit: group confidence aggregation takes the minimum across shards
- Unit: infeasible group returns DataRequest, not an exception
- Integration: full group submission → recommendation → execute flow
- Integration: low-confidence shard blocks the whole group correctly

---

## Cross-cutting rules

- Existing single-workload brute-force path is NOT modified
- `co_location_required=True` is the default and the only fully-built
  path in this build — `co_location_required=False` can return
  `NotImplementedError` for now if it adds too much scope, note this
  clearly if you take that shortcut
- All new endpoints follow existing tenancy scoping pattern
- All state-changing actions write to AuditLog
- structlog entries at solver entry/exit, log group_id and solve duration
- Run `pytest backend/tests/` after each backend step
- Run `pnpm typecheck` after each frontend step

---

## Pre-commit checklist

- [ ] Migration runs clean on fresh DB
- [ ] Existing single-workload tests still pass unchanged
- [ ] MILP solver test fixture produces verifiably optimal result
- [ ] Group submission with low-confidence shard returns DataRequest
- [ ] Group submission with infeasible SLA returns DataRequest, not a crash
- [ ] Co-location constraint is structurally enforced (not just checked
      post-hoc)
- [ ] Frontend groups list and detail pages render correctly
- [ ] `pnpm typecheck test` passes
- [ ] `pytest backend/tests/` passes
- [ ] Commit message: `feat: workload groups and MILP portfolio scheduling (v2)`
