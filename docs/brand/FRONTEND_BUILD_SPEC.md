# Arbiter — Frontend Build Prompt for Claude Code

> Use this prompt verbatim (or trim to taste) when handing off the Arbiter web app frontend to Claude Code. It encodes the visual + interaction language already established in the marketing site (`index.html`) so the product UI ships in lockstep with the brand.

---

## Mission

Build the production frontend for **Arbiter** — a GPU FinOps + carbon optimisation control plane for AI workloads. The app sits between observability tooling and execution infrastructure: it ingests workload metadata, evaluates candidate routes (provider · region · hardware · timing · precision), and either advises or executes the optimal placement against an objective function balancing **cost · carbon · latency · SLA constraints**.

The UI must feel **operational, intelligent, calm, and infrastructure-native** — Linear / Vercel / Palantir Foundry / Datadog, not a SaaS marketing dashboard. Engineers and FinOps leads are the primary users; both should feel the system is serious.

---

## Design tokens (lift exactly from the marketing site)

```css
:root {
  /* Surfaces */
  --bg:     #070908;   /* page */
  --bg-2:   #0d1110;   /* card / panel */
  --bg-3:   #141917;   /* hover / nested panel */

  /* Lines */
  --line:   #1f2622;   /* default border */
  --line-2: #2a332e;   /* emphasis border */

  /* Ink */
  --ink:    #e8eee9;   /* primary text */
  --ink-2:  #b6bdb7;   /* secondary text */
  --ink-3:  #6b736d;   /* tertiary / labels */
  --ink-4:  #3d433f;   /* disabled / axis */

  /* Signal */
  --accent:     #7CFFB2;   /* phosphor green — only for live / optimal / decision */
  --accent-dim: #4ea878;
  --warn:       #ffb86b;
  --danger:     #ff7a6b;

  /* Type */
  --serif: "Fraunces", "Times New Roman", serif;   /* display + numerals */
  --mono:  "JetBrains Mono", ui-monospace, Menlo, monospace;  /* everything else */
}
```

**Accent discipline.** Phosphor green is reserved. It only appears on:
- "live" status dots and pulse rings
- the *chosen* / optimal route, value, or recommendation
- progress completion
- a single hero CTA at most

Never use accent for decoration, hover backgrounds, large fills, or gradients-as-vibes. If two things on screen are green, one of them is wrong.

---

## Typography system

| Use | Family | Weight | Size | Tracking |
|---|---|---|---|---|
| Display headings (H1/H2) | Fraunces 300 | light | `clamp(28px, 3vw, 48px)` | `-0.02em` |
| Italic emphasis inside headings | Fraunces italic 400 | | inherit | inherit |
| Body / secondary copy | Fraunces 300 | light | 17–18px | `-0.005em` |
| Labels, tags, eyebrows, telemetry keys | JetBrains Mono | 400 | 9–11px | `0.18em` uppercase |
| Numerals (counters, savings, gCO₂e, $) | Fraunces 300, `font-variant-numeric: tabular-nums` | | 22–48px | `-0.02em` |
| Code, IDs, paths, model names, regions | JetBrains Mono | 400 | 11–13px | `0.04em` |

Rule of thumb: **serif for the human-readable narrative + numbers, mono for everything operational** (keys, IDs, statuses, timestamps).

---

## Layout principles

- **Max width**: `1280px` content; `var(--gutter): clamp(20px, 4vw, 56px)`.
- **Grid as scaffolding** — fixed-position 72px background grid masked by a soft radial. Subtle (`rgba(124,255,178,0.028)` lines), never decorative.
- **Borders over shadows.** 1px `--line` borders on every card; shadows only as an `inset` highlight on the primary button or a faint accent halo on the *active* node. No floating cards, no soft drop shadows.
- **Density.** Closer to Datadog than to Stripe. Telemetry strips are 5-up, padding 16–18px, line-height 1.45. Whitespace earns its place.
- **Section rhythm.** All marketing-style sections lead with a `§` mono eyebrow + serif headline + light kicker. Mirror this in the app for empty states and onboarding screens — never lose the typographic voice.
- **Corner cuts / hairline frames** on hero panels: 14px L-shaped corner brackets in accent at 0.5 opacity. Use these to mark "live" surfaces (the realtime orchestrator, the active decision panel) — sparingly.

---

## Component contracts

Build these as the foundation. Match the marketing site's geometry and motion exactly.

### 1. `<TopBar>`
- Brand mark on the left (rotating ring SVG, 28px, 18s linear infinite spin).
- Center: workspace switcher + breadcrumb in mono.
- Right: clock (UTC, tabular-nums), notification dot, avatar.

### 2. `<Card>` / `<Panel>`
- `bg-2`, 1px `--line`, 8–12px radius.
- Optional header: mono 10px `[ section · key ]` label.
- Optional footer: mono 9px metadata strip.
- States: default, `is-active` (border `rgba(124,255,178,0.35)` + faint `0 0 24px rgba(124,255,178,0.06)` halo), `is-stale` (opacity 0.55).

### 3. `<TelemetryStrip>` (5-up grid, 1px gap on `--line` background)
Each cell:
```
┌─────────────────────────┐
│ DECISION                 │  ← mono key, 9.5px, ink-3, 0.18em uppercase
│ CoreWeave                │  ← serif 26px tabular-nums, ink
│ fra · eu-central         │  ← mono 10px, ink-3
└─────────────────────────┘
```
Numerical cells include a 2px `--line` track with an accent fill bar bound to a normalized 0–1 value, transitioned over 1s `cubic-bezier(.4,0,.2,1)`.

### 4. `<DimList>` (sequential evaluator)
Six rows with `grid-template-columns: 22px 1fr auto 16px`:
- mono index `01..06`, ink-4 → accent on active/done
- mono key, lowercase, 11px
- mono value, 11px
- 8px state dot: `ink-4` idle → `accent` (pulsing, 1.2s) active → `accent-dim` done

Active row gets `rgba(124,255,178,0.04)` background + inset 1px `rgba(124,255,178,0.18)` ring. Phase duration 380ms; 120ms gap between rows.

### 5. `<RouteMap>`
- SVG canvas, ingress halo on the left, 4 candidate provider nodes on the right.
- Three line states: `is-cand` (rgba accent 0.35), `is-rej` (line-2, dashed `2 4`, 0.4 opacity), `is-active` (gradient stroke `lineGrad`, 1.6 stroke-width).
- On decision: animate a stroke-dashed `route-flow` along the chosen path, `flow` keyframe 2.4s linear infinite, with a `drop-shadow(0 0 4px rgba(124,255,178,0.6))`.
- Active node: rect fill `rgba(124,255,178,0.06)`, accent stroke, `drop-shadow(0 0 12px rgba(124,255,178,0.25))`, region label flips to accent.

### 6. `<JobCard>`
Mono ID `inference-job-{n}`, serif/mono key-value rows (model, class, tokens, residency), divider, status row with state-driven dot color and copy ("received · awaiting decision" → "rerouted · coreweave · fra").

### 7. `<Tag>` / `<Pill>`
Mono 9px uppercase, 0.22em tracking, 1px `--line-2` border, 3px radius, padding `2px 6px`. Variants: `default`, `accent`, `warn`, `danger` — color the *text* and *border*, not the background, except for `accent` which uses `rgba(124,255,178,0.08)` fill.

### 8. `<Button>`
- **Primary**: solid accent, ink `#062014`, 1px inset `rgba(255,255,255,0.15)` highlight; hover lifts 1px and gains `0 0 0 4px rgba(124,255,178,0.18)` ring.
- **Ghost**: transparent, `--line-2` border on hover, `ink-2 → ink` color shift, optional `→` arrow that translateX(2px) on hover.
- **Danger / Warn**: same shape, color-only swap.
- All buttons: 12px mono, 0.04em letter-spacing, 6px radius, `white-space: nowrap`, 180ms ease transitions.

### 9. `<Sparkline>` / `<Chart>`
- Axes: `--ink-4`, 1px.
- Baseline series: `--ink-3`, dashed `repeating-linear-gradient(90deg, var(--ink-3) 0 4px, transparent 4px 7px)`.
- Optimised series: solid accent, 2px, `drop-shadow(0 0 6px rgba(124,255,178,0.4))`.
- Always show the gap between baseline and optimised — that's the product story.

### 10. `<EmptyState>`
- Eyebrow `[ § no data ]`, serif headline ("Awaiting first workload."), mono kicker.
- Subtle dashed `--line` border. No illustrations. Copy carries the weight.

---

## Motion language

Calm, deliberate, never jittery. Steal these exact constants:

```css
--ease-out:  cubic-bezier(.4, 0, .2, 1);
--ease-soft: cubic-bezier(.16, 1, .3, 1);
```

| Element | Property | Duration | Easing |
|---|---|---|---|
| Hover (color, border) | all | 180ms | ease |
| Bar fills, value tweens | width / number | 800–1000ms | `--ease-out` |
| Card promote / focus | border, box-shadow | 400ms | ease |
| Pulse dots | opacity | 1.6s | ease-in-out infinite |
| Active-node halo | drop-shadow | 400ms | ease |
| Route-flow dash | stroke-dashoffset | 2.4s | linear infinite |
| Source ingress ring | scale + opacity | 3s | ease-out infinite |

**Number tweens are mandatory.** Telemetry values must `requestAnimationFrame`-interpolate from the previous value to the new one with a `1 - (1-t)^3` ease. Never snap.

**No spring physics, no parallax, no scroll-jacking, no parallaxed gradients.** If something needs to "feel alive," it's a 1.6s opacity pulse on a dot, not a particle system.

---

## Page archetypes to build

1. **Workloads** — a table of jobs (mono ID, model, class, status, last decision, savings, gCO₂e). Row hover reveals a 1px accent left-edge. Click → side drawer with the full decision trace.
2. **Decision trace** — the marketing-site `<RouteMap>` + `<DimList>` + `<TelemetryStrip>`, but for a single historical job. Predicted vs. actual deltas are the centerpiece.
3. **Catalog** — provider × region × hardware × precision matrix. Confidence bars (`--w` 0..1 → accent gradient) per row.
4. **Policies** — YAML editor on the left, live evaluation preview on the right. Decision queue underneath.
5. **Reports** — variance methodology, savings summary, carbon ledger. Print-ready (no transitions in print).
6. **Settings** — workspace, integrations (Python SDK, CLI `arbiterctl`, GitHub Action, Kubeflow / Airflow), API keys.

For every page: serif H1 with one italic emphasis word, mono `§` eyebrow, ≤80ch lede in serif 18px ink-2.

---

## Anti-patterns (do not ship)

- ❌ Glassmorphism, neumorphism, soft shadows, blurred dialogs.
- ❌ Gradient hero backgrounds outside the established radial glow.
- ❌ Emoji, illustrated empty states, hand-drawn doodles.
- ❌ Confetti, success animations, gamified streaks.
- ❌ Inter / Roboto / system-ui as the primary font.
- ❌ Tooltips that explain what a column already labels.
- ❌ Color-coded categories beyond the four signal colors above.
- ❌ Any animation longer than 1.2s for a single transition (route-flow loop is the exception).

---

## Stack & engineering

- **Framework**: Next.js 14 App Router + TypeScript strict.
- **Styling**: Tailwind v4 with the tokens above as CSS vars; component primitives from Radix UI (unstyled, you skin them).
- **Charts**: Visx (D3-based, controllable). Never Chart.js / Recharts defaults.
- **Tables**: TanStack Table v8 with virtualization; mono cells, serif numerals.
- **State**: TanStack Query for server state, Zustand for ephemeral UI state.
- **Realtime**: SSE (preferred) or WebSocket subscription per workload — append-only event stream.
- **Accessibility**: WCAG AA contrast against `--bg`. Keyboard nav for all interactive primitives. `prefers-reduced-motion` disables route-flow, pulse dots, ingress ring.
- **Testing**: Playwright for the orchestrator interaction (route swap, dim sequence completion, telemetry tween settles).

---

## Reference

The marketing site at `index.html` is the visual canon. When in doubt:
- Match its grid, gutter, type ramp, and accent discipline 1:1.
- Re-use its `.orchestrator`, `.tele`, `.dim-list`, `.route-svg`, `.job-card` CSS as the starting point for the equivalent app components.
- Preserve the *quiet* — the marketing site convinces by restraint, not by volume. The product UI must do the same.

> If a screen could pass for a Linear settings page or a Foundry ops console, you're on track. If it could pass for a Vercel landing page, you've over-marketed it.
