# Arbiter — Frontend Update Plan (Stakes Features)

> This file guides Claude Code to build the frontend for the 5 features defined in `stakes.md`.
> Read `stakes.md` for the full backend spec of each feature before starting any frontend work.
> Do not modify any existing file unless explicitly stated below.
> Follow all conventions in `frontend/CLAUDE.md`.

---

## Prerequisites

Before starting any feature here:
- The corresponding backend feature in `stakes.md` must be complete and endpoints must be live.
- Run `pnpm gen:api` to regenerate types from the updated OpenAPI spec.
- All new components use TanStack Query for data fetching, Tailwind for styling, Recharts for charts.
- All new routes are added to `frontend/src/App.tsx` and the sidebar in `frontend/src/components/layout/`.

---

## Feature 1 — Cross-Hardware Abstraction

**Frontend work required:** None.

The existing catalog hardware table at `/catalog/hardware` will automatically surface TPU and AMD units once the backend adapter layer is live. No frontend changes needed.

**Verify after backend is done:** Navigate to `/catalog/hardware` and confirm TPU and AMD units appear alongside NVIDIA units.

---

## Feature 2 — Intent-Aware Request Routing

**Goal:** Show the routing decision (tier, complexity score, rationale, alternatives) on the workload detail page.

### Files to create

```
frontend/src/routes/workloads/
    RoutingDecisionPanel.tsx
```

### Files to extend

```
frontend/src/routes/workloads/{id}.tsx   # Add RoutingDecisionPanel below the Recommendation panel
```

### Prompt

> Feature 2 frontend. Load `frontend/CLAUDE.md`. Read the `POST /api/v1/workloads/{id}/route` contract from `stakes.md` (Feature 2 spec — `RoutingDecision` schema).
>
> Plan, then wait for approval. Then build.
>
> Build `RoutingDecisionPanel.tsx`:
> - Calls `POST /api/v1/workloads/{id}/route` via TanStack Query mutation on mount (if workload status is `ready` or later).
> - Displays: tier badge (simple / moderate / complex, colour-coded), complexity score as a horizontal progress bar (0.0–1.0), rationale text, alternatives list (model name + cost_weight for each).
> - Shows a "Re-route" button that re-fires the mutation. Button is disabled with a tooltip in shadow mode.
> - Shows a loading skeleton while the mutation is in flight.
> - On error, shows an inline error message (not a toast).
>
> Extend the workload detail page to render `<RoutingDecisionPanel />` below the existing Recommendation or DataRequest panel.
>
> Tests: Vitest + RTL. Test: panel renders tier badge correctly for each tier value. Test: Re-route button is disabled in shadow mode.
>
> Verify: `pnpm typecheck test`. Open a workload in ready state, confirm routing decision appears. Commit `feat: routing decision panel on workload detail`.

---

## Feature 3 — Green Compute Dashboard

**Goal:** Standalone `/green-compute` page with live carbon metrics, grid intensity heatmap, per-workload CO₂e table, and animated savings ticker.

### Files to create

```
frontend/src/routes/green-compute/
    index.tsx
    CarbonSummaryPanel.tsx
    GridIntensityMap.tsx
    WorkloadCarbonTable.tsx
    SavingsTicker.tsx

frontend/src/components/charts/
    CarbonTrendChart.tsx
    IntensityGauge.tsx
```

### Files to extend

```
frontend/src/App.tsx                            # Add route at /green-compute
frontend/src/components/layout/Sidebar.tsx      # Add nav link
```

### Prompt

> Feature 3 frontend. Load `frontend/CLAUDE.md`. Read the Feature 3 spec in `stakes.md` for the full component list, SSE endpoint, and API calls.
>
> Plan, then wait for approval. Then build.
>
> Build order:
>
> 1. `CarbonTrendChart.tsx` — reusable Recharts LineChart. Props: `data: { date: string, co2e_kg: number }[]`, `period: "30d" | "90d"`. No data fetching inside — pure display component.
>
> 2. `IntensityGauge.tsx` — single-region intensity gauge. Props: `region: string, value: number, unit: "gCO2/kWh"`. Colour: green < 100, yellow 100–300, red > 300. Pure display component.
>
> 3. `CarbonSummaryPanel.tsx` — fetches `GET /api/v1/reports/summary` and `GET /api/v1/validation/summary`. Renders total CO₂e saved vs naive baseline. Renders `<CarbonTrendChart />` for 30-day and 90-day periods with a toggle.
>
> 4. `GridIntensityMap.tsx` — subscribes to SSE at `/api/v1/sse/carbon` via `lib/sse.ts`. Renders a table of regions. Each row: region name, current gCO₂/kWh, colour-coded band badge (green / yellow / red per thresholds in spec), `<IntensityGauge />`. Falls back to last known value if SSE drops.
>
> 5. `WorkloadCarbonTable.tsx` — fetches `GET /api/v1/workloads` and joins to `ValidationRecord` data. Columns: workload name, class, predicted CO₂e, actual CO₂e, variance %. Sortable by variance. Variance > 25% highlighted in red.
>
> 6. `SavingsTicker.tsx` — reads cumulative CO₂e saved from `GET /api/v1/reports/summary`. On mount, animates a counter from 0 up to the current value over 1.5s using `requestAnimationFrame`. Updates live via TanStack Query polling every 30s.
>
> 7. `index.tsx` — page layout. Grid: `CarbonSummaryPanel` top-left, `SavingsTicker` top-right, `GridIntensityMap` middle full-width, `WorkloadCarbonTable` bottom full-width.
>
> Add `/green-compute` to `App.tsx` and a nav link to the sidebar.
>
> Tests: Vitest + RTL. Test: `GridIntensityMap` renders correct colour badge for each intensity band. Test: `SavingsTicker` renders a number. Test: `WorkloadCarbonTable` highlights rows with variance > 25%.
>
> Verify: `pnpm typecheck test`. Navigate to `/green-compute`, confirm all panels render with seeded data, SSE updates visible in grid map. Commit `feat: green compute dashboard`.

---

## Feature 4 — Automated Unit Economics Attribution

**Goal:** New `/unit-economics` page where customers define business metrics, ingest outcome events, and view cost-per-unit attribution over time.

### Files to create

```
frontend/src/routes/unit-economics/
    index.tsx
    MetricManager.tsx
    AttributionChart.tsx
    AttributionTable.tsx
```

### Files to extend

```
frontend/src/App.tsx                            # Add route at /unit-economics
frontend/src/components/layout/Sidebar.tsx      # Add nav link
```

### Prompt

> Feature 4 frontend. Load `frontend/CLAUDE.md`. Read the Feature 4 spec in `stakes.md` for all API endpoints and data model shapes (`BusinessMetric`, `CostAttribution`).
>
> Plan, then wait for approval. Then build.
>
> Build order:
>
> 1. `MetricManager.tsx` — two-panel component.
>    - Left: list of existing `BusinessMetric` records from `GET /unit-economics/metrics`. Each row shows name, unit, description. No delete (metrics are append-only).
>    - Right: create form with fields `name`, `unit`, `description`. Submits to `POST /unit-economics/metrics`. Invalidates the list query on success. Inline validation — name required, unit required.
>
> 2. `AttributionChart.tsx` — Recharts LineChart. Fetches `GET /unit-economics/attribution/trend` with the selected `metric_id`. X-axis: week. Y-axis: cost_per_unit (USD). Secondary line: co2e_per_unit. Metric selector dropdown above the chart. Shows empty state if no attribution data yet.
>
> 3. `AttributionTable.tsx` — fetches `GET /unit-economics/attribution?metric_id=&from=&to=`. Date range picker (from / to). Columns: period, total cost, total CO₂e, total outcomes, cost/unit, CO₂e/unit, workload count. Exportable to CSV via a button (client-side, using the fetched data).
>
> 4. `index.tsx` — page layout. Top: `<MetricManager />`. Middle: `<AttributionChart />`. Bottom: `<AttributionTable />`. Metric selection in `AttributionChart` drives the `metric_id` passed to `AttributionTable` (lifted state in `index.tsx`).
>
> Add `/unit-economics` to `App.tsx` and a nav link to the sidebar.
>
> Tests: Vitest + RTL. Test: `MetricManager` create form validates required fields. Test: `AttributionTable` renders correct column headers. Test: metric selection in chart updates table query param.
>
> Verify: `pnpm typecheck test`. Create a metric, confirm it appears in the list. Select it, confirm chart and table render (empty state acceptable if no attribution computed yet). Commit `feat: unit economics attribution page`.

---

## Feature 5 — Edge-to-Cloud Orchestration

**Goal:** New `/edge` page showing registered edge nodes, their live status, and capacity. Extend recommendation display to badge edge-targeted recommendations.

### Files to create

```
frontend/src/routes/edge/
    index.tsx
    EdgeNodeDetail.tsx
```

### Files to extend

```
frontend/src/App.tsx                                      # Add route at /edge and /edge/:id
frontend/src/components/layout/Sidebar.tsx                # Add nav link
frontend/src/routes/workloads/RoutingDecisionPanel.tsx    # Add edge node badge if node_type === "edge"
```

### Prompt

> Feature 5 frontend. Load `frontend/CLAUDE.md`. Read the Feature 5 spec in `stakes.md` for all API endpoints and model shapes (`EdgeNode`, `EdgeHeartbeat`, `EdgeWorkloadAssignment`).
>
> Plan, then wait for approval. Then build.
>
> Build order:
>
> 1. `index.tsx` — edge nodes list page.
>    - Fetches `GET /edge/nodes`. Polling interval 30s (nodes heartbeat every 30s).
>    - Table columns: name, location, region, status badge (online=green / degraded=yellow / offline=red), last heartbeat (relative time e.g. "12s ago"), available capacity % as a mini progress bar.
>    - Clicking a row navigates to `/edge/:id`.
>    - Empty state: "No edge nodes registered. See the registration guide to connect your first node."
>
> 2. `EdgeNodeDetail.tsx` — node detail page at `/edge/:id`.
>    - Fetches `GET /edge/nodes/{id}`. Polling 15s.
>    - Header: node name, status badge, location, region.
>    - Capacity panel: available_capacity_pct and current_load_pct as two gauges side by side.
>    - Metrics panel: power draw, memory, temp from the latest heartbeat `metrics` JSONB — render as labelled stat tiles.
>    - Active workloads panel: list of `active_workload_ids` as links to `/workloads/{id}`.
>    - Assignments panel: fetches `GET /edge/assignments` filtered by node. Columns: workload name, assigned_at, status badge.
>
> 3. Extend `RoutingDecisionPanel.tsx` — if `Recommendation.config.node_type === "edge"`, render an "Edge" badge next to the tier badge, and show the edge node name (look up from `GET /edge/nodes/{edge_node_id}`).
>
> Add `/edge` and `/edge/:id` to `App.tsx`. Add a single "Edge Nodes" nav link to the sidebar pointing to `/edge`.
>
> Tests: Vitest + RTL. Test: status badge renders correct colour for each status value. Test: empty state renders when node list is empty. Test: `RoutingDecisionPanel` renders Edge badge when `node_type === "edge"`.
>
> Verify: `pnpm typecheck test`. Register a test edge node via the API, confirm it appears in the list with correct status. Click through to detail, confirm capacity and metrics render. Commit `feat: edge nodes dashboard`.

---

## Build order

Build features in this sequence — each depends on the previous backend being done:

1. Feature 3 (Green Compute) — no dependency on other stakes features, can start immediately after backend F3 is live.
2. Feature 2 (Routing Decision Panel) — depends on backend F2.
3. Feature 4 (Unit Economics) — depends on backend F4.
4. Feature 5 (Edge Dashboard) — depends on backend F5, and extends F2's `RoutingDecisionPanel`.
5. Feature 1 — no frontend work.

---

## Priming prompt for each frontend feature session

> Read `CLAUDE.md`, `frontend/CLAUDE.md`, `@docs/DESIGN.index.md`, and `FRONTENDUPDATE.md`.
>
> Tell me which frontend feature we are building today. Load only these slices:
> - Features 2, 4, 5: `@docs/DESIGN.api.md`
> - Feature 3: `@docs/DESIGN.api.md` + `@docs/DESIGN.services.md` (§5.4, §5.6 only)
> - Feature 5 only: also load `@docs/DESIGN.services.md` (§5.8)
>
> Run `pnpm gen:api` before writing any component. Confirm types are up to date. No code yet.

---

## Pre-commit checklist (all features)

> Before commit: `pnpm typecheck test` passes. No `any` types introduced. All new components have at least one Vitest test. New routes added to `App.tsx`. Nav link added to sidebar. Commit message follows `feat: <feature name> frontend`. Show `git diff --stat` before committing.
