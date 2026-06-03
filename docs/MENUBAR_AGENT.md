# Arbiter — Menu Bar Agent
## Product Plan v1.0

---

## What it is

A lightweight macOS menu bar agent that gives operators ambient awareness
of Arbiter without opening a browser. Not a full desktop app. A persistent
system-tray presence that surfaces the most critical signals and links
directly to the web dashboard for anything deeper.

---

## Why build it

- Engineers and FinOps leads keep terminals and dashboards open all day —
  a menu bar item fits that workflow without adding a new window
- Reinforces the "always-on control plane" identity of Arbiter
- Low build cost relative to a full Electron app
- Enterprises can approve a menu bar agent faster than a full desktop app
- Creates a distribution channel — visible in the OS at all times

---

## What it shows

### Menu bar string (always visible)
```
⌁ $1,240 saved  ·  Shadow
```
- Cumulative savings today (updates every 5 min)
- Current operational mode
- If variance regression detected: `⌁ ⚠ variance spike`
- If recommendation pending in advisory mode: `⌁ 3 pending`

### Dropdown panel (click to open)

```
┌─────────────────────────────────────┐
│ ARBITER                    ⌁  LIVE  │
│ ops/west · shadow mode              │
├─────────────────────────────────────┤
│ SAVINGS TODAY                       │
│ $1,240          ▼ 38.4% vs baseline │
│                                     │
│ CO₂E AVOIDED                        │
│ 142 kg          30-day: 11,842 kg   │
├─────────────────────────────────────┤
│ ACTIVE WORKLOADS          12        │
│ PENDING RECOMMENDATIONS    3  →     │
│ VALIDATION VARIANCE      ±9.2%      │
├─────────────────────────────────────┤
│ GRID INTENSITY · EU-WEST-2          │
│ ████░░░░  187 gCO₂/kWh  MODERATE   │
├─────────────────────────────────────┤
│ Open Dashboard →                    │
│ Apply Recommendations →             │
│ Shadow Report →                     │
├─────────────────────────────────────┤
│ Workspace: ops/west        ···      │
└─────────────────────────────────────┘
```

---

## Notifications

| Trigger | Notification |
|---------|-------------|
| New recommendation ready | "3 recommendations ready — $420 savings available" |
| Variance regression | "Variance spike detected on training workloads — review recommended" |
| Mode promoted/demoted | "Mode changed: Shadow → Advisory" |
| Carbon intensity drops | "Grid intensity low in eu-west-2 — good time to schedule batch jobs" |

Notifications are opt-in per type. No noise by default.

---

## Tech stack

| Layer | Choice | Reason |
|-------|--------|--------|
| Framework | Tauri (Rust + WebView) | Smaller binary than Electron, native macOS feel |
| UI | React + same design tokens as web app | Reuse existing component language |
| Auth | API key stored in macOS Keychain | Secure, no re-login |
| Data | Polls Arbiter REST API every 5 min | SSE for live grid intensity |
| Distribution | Direct download + Homebrew cask | Easy for engineers |

Electron is an alternative if Tauri is too new — same UI approach, larger binary.

---

## Screens / states

### Connected + Shadow mode
Default state. Shows savings, workload count, grid intensity.

### Connected + Advisory mode
Shows pending recommendation count with a direct "Apply →" link.
Recommendations open in the web dashboard.

### Connected + Autonomous mode
Minimal display — decisions are automatic. Shows decisions log count
and any anomalies. Green accent on mode indicator.

### Variance warning
Amber accent on mode indicator. Warning panel replaces grid intensity.
Links to Validation page in dashboard.

### Disconnected / API unreachable
```
⌁ offline
```
Grey accent. Dropdown shows last known values with "last updated X min ago".

### Not configured
First launch — prompts for API key and workspace URL.
Opens a small setup window (not the full dashboard).

---

## Build phases

### Phase 1 — Read-only agent (MVP)
- Menu bar string with savings + mode
- Dropdown with key metrics
- Notifications for recommendations and variance
- Links to web dashboard for all actions
- macOS only

**Effort:** 2–3 weeks solo

### Phase 2 — Light actions
- Apply recommendations directly from dropdown (advisory mode)
- Dismiss/snooze notifications
- Quick mode status view

**Effort:** 1–2 weeks

### Phase 3 — Windows + Linux support
- Windows system tray
- Linux AppIndicator
- Homebrew + winget + snap distribution

**Effort:** 1–2 weeks

---

## Distribution

| Channel | How |
|---------|-----|
| Direct download | GitHub releases — `.dmg` for macOS |
| Homebrew | `brew install --cask arbiter` |
| Arbiter dashboard | "Download desktop agent" link in Settings |
| README | Listed alongside SDK and CLI |

---

## Identity / design rules

- Follows the same token system as the web app — `#070908` bg, `#7CFFB2` accent
- JetBrains Mono for all text in the dropdown panel
- Compass mark `⌁` as the menu bar icon (monochrome, 16×16)
- No gradients, no shadows, no decorative elements
- Accent `#7CFFB2` only on: live status dot, positive savings delta,
  active recommendation count
- Dropdown width: 320px fixed
- Corner brackets on the dropdown panel header (identity system)

---

## When to build it

Not now. Build after:

1. First paying customer
2. Web dashboard stable and in daily use
3. SDK and CLI adopted by at least one design partner

The menu bar agent is a retention and engagement tool — it only has value
when there is real data to show. Ship it when the product has live users,
not before.
