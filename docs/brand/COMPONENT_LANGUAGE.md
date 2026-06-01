# ARBITER COMPONENT LANGUAGE
## UI Structure, Rhythm, and Implementation Standards — v1.0

---

## 01. Design Axioms

Before component specifications, four axioms that govern every decision:

1. **Data is the content.** Components exist to present information, not to create visual interest. If a component is decorative, it should not exist.

2. **Density is a feature.** Arbiter serves engineers and FinOps leads who need to see a lot at once. Generous white space is not always appropriate. Information density, when organized correctly, is a sign of respect.

3. **Consistency enables speed.** Every table looks the same. Every panel follows the same rules. This allows users to read Arbiter at scanning speed, not reading speed.

4. **The structure is the design.** No component requires decoration to communicate its purpose. The layout, the typographic hierarchy, and the color of a status badge are sufficient. Nothing else is needed.

---

## 02. Design Tokens (canonical)

```css
:root {
  --bg:         #070908;   /* page */
  --bg-2:       #0d1110;   /* card / panel */
  --bg-3:       #141917;   /* hover / nested panel */
  --line:       #1f2622;   /* default border */
  --line-2:     #2a332e;   /* emphasis border */
  --ink:        #e8eee9;   /* primary text */
  --ink-2:      #b6bdb7;   /* secondary text */
  --ink-3:      #6b736d;   /* labels / tertiary */
  --ink-4:      #3d433f;   /* disabled / axis */
  --accent:     #7cffb2;   /* phosphor green — live / optimal / decided only */
  --accent-dim: #4ea878;
  --warn:       #ffb86b;
  --danger:     #ff7a6b;
}
```

Typography:
- Display / numerals / body: Fraunces 300 (italic 400 for heading emphasis)
- All UI / operational: JetBrains Mono 400
- No other typefaces permitted

---

## 03. Spacing System

Base unit: `4px`

```
2px   — icon + label gap
4px   — within a data cell
8px   — between related elements
12px  — standard component padding
16px  — section internal padding
24px  — between component groups
32px  — between page sections
48px  — top-of-page breathing room
64px  — display sections only
```

Table rows: `12px` vertical padding. Cards: `16–24px`. Never outside this scale.

---

## 04. Layout

### Page Structure

```
[Sidebar 220px] | [Mode Banner 36px]
                | [Page Header]
                | [Content Area — max 1280px]
                |   Summary panels
                |   Primary table / chart
                |   Detail panels
```

Grid: 12-column, `16px` gap, gutter `clamp(20px, 4vw, 56px)`.

---

## 05. Navigation

### Sidebar

```
Width:          220px, fixed
Background:     #070908
Border-right:   1px #1F2622
Nav items:      JetBrains Mono 11px, uppercase, tracked 0.18em
Active:         2px #7CFFB2 left border, text #E8EEE9
Inactive:       text #6B736D
Hover:          text #B6BDB7, 120ms
Sections:       1px #1F2622 separator, 24px vertical margin
```

No icons in nav — labels only.

### Mode Banner

```
Height:         36px
Background:     #0D1110
Border-bottom:  1px #1F2622
Typography:     JetBrains Mono 11px, uppercase, tracked 0.1em
```

| Mode | Dot | Text |
|------|-----|------|
| Shadow | `#3D433F` | `#6B736D` |
| Advisory | `#6B736D` | `#6B736D` |
| Gated | `#FFB86B` | `#FFB86B` |
| Autonomous | `#7CFFB2` | `#7CFFB2` + ambient pulse |

Never hidden. Never decorative.

---

## 06. Components

### 06.1 Data Table

```
Header:         JetBrains Mono 10px, #6B736D, uppercase, tracked 0.1em
                border-bottom: 1px #1F2622
Rows:           JetBrains Mono 13px, #E8EEE9
                padding: 12px 16px
                border-bottom: 1px #1F2622
                hover: background #0D1110, 80ms
Height:         44px standard / 52px with sub-line
Radius:         0
Pagination:     mono, right-aligned — "1–25 of 312  ← →"
```

Text columns left-aligned. Numeric columns right-aligned (always). Status columns left with badge.
No zebra striping.

### 06.2 Stat Panel

```
Container:      background #0D1110, border 1px #1F2622, radius 4px, padding 16px 20px
Label:          JetBrains Mono 10px, #6B736D, uppercase, tracked 0.1em
Value:          Fraunces 300 28px, tabular-nums, #E8EEE9
Delta:          JetBrains Mono 11px — positive: #7CFFB2 "↑ 12.4%" / negative: #FF7A6B "↓ 3.1%"
Period:         JetBrains Mono 11px, #6B736D
```

Numerals use Fraunces. No icons.

### 06.3 Status Badge

```
Structure:      inline-flex, gap 6px
Dot:            4px circle

Shadow:         dot #3D433F,  label #6B736D
Advisory:       dot #6B736D,  label #6B736D
Gated:          dot #FFB86B,  label #FFB86B
Autonomous:     dot #7CFFB2,  label #7CFFB2
Online:         dot #7CFFB2,  label #6B736D
Offline:        dot #FF7A6B,  label #6B736D
Degraded:       dot #FFB86B,  label #6B736D
```

No fill. No border. Dot + label only.

### 06.4 Card / Panel

```
Container:      background #0D1110, border 1px #1F2622, radius 8–12px
Header:         JetBrains Mono 10px, #6B736D — "[ section · key ]"
Footer:         JetBrains Mono 9px, #3D433F

is-active:      border rgba(124,255,178,0.35)
                box-shadow: 0 0 24px rgba(124,255,178,0.06)
is-stale:       opacity 0.55
```

### 06.5 Recommendation Card

```
Container:      background #0D1110, border 1px #1F2622, radius 4px
                border-left: 2px #7CFFB2 — rank-1 only
Header:         JetBrains Mono 13px, #E8EEE9
Metrics:        4-column grid
                label: JetBrains Mono 10px #6B736D
                value: Fraunces 300 14px #E8EEE9
Explanation:    JetBrains Mono 12px, #B6BDB7
Alternatives:   collapsed, JetBrains Mono 11px #6B736D
Actions:        ghost buttons, right-aligned
```

### 06.6 TelemetryStrip (5-up)

```
Grid:           5 columns, 1px #1F2622 gap
Cell key:       JetBrains Mono 9.5px, #6B736D, uppercase, tracked 0.18em
Cell value:     Fraunces 300 26px, tabular-nums, #E8EEE9
Cell sub:       JetBrains Mono 10px, #6B736D
Track bar:      2px #1F2622 rail, #7CFFB2 fill, 1000ms cubic-bezier(.4,0,.2,1)
```

### 06.7 DimList (sequential evaluator)

```
Columns:        22px index | 1fr key | auto value | 16px dot
Index:          JetBrains Mono 10px — idle: #3D433F | done: #7CFFB2
Key:            JetBrains Mono 11px, lowercase
Dot:            8px — idle: #3D433F | active: #7CFFB2 pulse 1.2s | done: #4EA878
Active row:     background rgba(124,255,178,0.04)
                box-shadow: inset 0 0 0 1px rgba(124,255,178,0.18)
Phase:          380ms, 120ms gap between rows
```

### 06.8 Button

```
Primary:        background #7CFFB2, color #062014
                JetBrains Mono 12px, uppercase, tracked 0.04em
                padding: 8px 16px, radius 6px
                box-shadow: inset 0 0 0 1px rgba(255,255,255,0.15)
                hover: background #4EA878
                       box-shadow: 0 0 0 4px rgba(124,255,178,0.18)
                transition: 180ms ease
                one per page only

Ghost:          transparent, no border default
                hover: border 1px #2A332E, color #E8EEE9
                optional → arrow: translateX(2px) on hover
                transition: 180ms ease

Danger:         border 1px #FF7A6B, color #FF7A6B
                hover: background rgba(255,122,107,0.08)
```

Max height: 36px. Radius max: 6px.

### 06.9 Tag / Pill

```
Typography:     JetBrains Mono 9px, uppercase, tracked 0.22em
Border:         1px, radius 3px, padding 2px 6px
Background:     transparent (all except accent variant)

default:        text #6B736D, border #1F2622
accent:         text #7CFFB2, border rgba(124,255,178,0.35), bg rgba(124,255,178,0.08)
warn:           text #FFB86B, border #FFB86B
danger:         text #FF7A6B, border #FF7A6B
```

### 06.10 Input / Form Field

```
Container:      background #070908, border 1px #2A332E, radius 2px
                focus: border #6B736D, 120ms
                error: border #FF7A6B
Label:          JetBrains Mono 11px, #6B736D, uppercase, tracked 0.08em
Input text:     JetBrains Mono 13px, #E8EEE9
Placeholder:    JetBrains Mono 13px, #3D433F
Height:         36px single-line
```

Label always above field. No floating labels. No animated transitions.

### 06.11 Chart Standards

**Line chart:**
- Panel background: `#0D1110`
- Grid: `1px #1F2622` horizontal only
- Axis labels: JetBrains Mono 10px `#6B736D`
- Baseline series: `#6B736D` dashed, `1px`
- Optimised series: `#7CFFB2` solid, `2px`, `drop-shadow(0 0 6px rgba(124,255,178,0.4))`
- Always show baseline vs. optimised gap — that is the product story
- No area fill
- Tooltip: `background #141917`, `border 1px #2A332E`, JetBrains Mono 11px

**Bar chart:**
- Default fill: `#2A332E`
- Highlighted bar: `#7CFFB2` only
- No rounded bars

**Gauge:**
- Track: `#1F2622`
- Fill: signal color (accent / warn / danger)
- Value: Fraunces 300 20px, label JetBrains Mono 11px below

**Sparkline:**
- Baseline: `#6B736D` dashed
- Optimised: `#7CFFB2` 2px solid

**Forbidden:** gradient fills, multiple accent lines, animation on data update, colored-swatch legends.

---

## 07. Watermark Usage

Compass mark as watermark:
- PDF/ESG reports — bottom-right, `opacity: 0.06`
- Export artifacts — header, `opacity: 0.12`
- Empty states — centered, `opacity: 0.04`

Color: `#E8EEE9` always. Never accent. Never animated. Min size: 48px reports, 32px empty states.

---

## 08. Empty States

```
Eyebrow:        JetBrains Mono 10px, #3D433F — "[ § no data ]"
Message:        Fraunces 300 18px, #6B736D — descriptive, not apologetic
Sub-message:    JetBrains Mono 11px, #3D433F — what populates this
Watermark:      compass mark 64px, opacity 0.04
CTA:            ghost button or none
```

- ✓ "No workloads submitted in the selected period."
- ✗ "Nothing here yet! Submit your first workload to get started."

---

## 09. Dashboard Integration Standards

- Background: `#070908` — exact, no approximations
- Typography fallback: JetBrains Mono — Fraunces never embedded in partner surfaces
- Accent `#7CFFB2` preserved — no partner recoloring
- Compass watermark at `opacity: 0.08` on all embedded panels
- Signal colors not remapped

---

## 10. Navbar Behavior

Fixed sidebar, non-collapsible ≥1280px.
- 1024–1279px: 48px icon-only collapse
- <1024px: slide-over, triggered by compass mark

Never auto-collapses. Operational tools require constant nav access.

---

## 11. UI Consistency Standards

1. Every table: same header and row styles — no custom implementations
2. Stat panel numerals: Fraunces; labels and deltas: JetBrains Mono
3. Status badges: dot + label only — no fills
4. Numeric columns: always right-aligned
5. Mode banner: always topmost in content area
6. Accent `#7CFFB2`: at most one element per visual group
7. Destructive actions: confirmation required — no single-click deletes
8. Tooltips: JetBrains Mono text only — no rich content
9. Loading: scan animation only — no spinners
10. Errors: danger border + mono text below field — no modal validation
