# ARBITER IDENTITY SYSTEM
## Internal Design Governance — v1.0

---

## 01. Platform Identity

Arbiter is an AI infrastructure platform. An inference orchestration layer. A compute optimization control plane.

The identity must reflect that operational reality — not abstract it away with metaphor, warmth, or decoration. Every visual decision is a statement about what kind of system Arbiter is: one that engineers trust with critical workloads.

The identity is not a brand in the consumer sense. It is a system identity — coherent, load-bearing, and invisible when it is working correctly.

---

## 02. Primary Atmosphere

| Attribute | Definition |
|-----------|------------|
| Infrastructural | Feels built, not styled. Closer to a terminal than a dashboard. |
| Restrained | Nothing present without purpose. No decoration. No softening. |
| Operational | Optimized for sustained use under cognitive load. |
| Directional | The system always orients the user. Never leaves them lost. |
| Premium | Density and precision signal capability, not simplicity. |
| Calm | Low visual noise. Predictable rhythm. No surprise except where meaningful. |
| Intelligent | The system appears to know things. Recommendations are confident. |
| Enterprise-grade | Audit trails. Explainability. Institutional trust. |

**Reference systems:** Mission control interfaces. Aerospace instrumentation. Observability tooling (Grafana, Honeycomb). Terminal environments. Navigation systems.

**Anti-references:** Generic AI startup UI. Cyberpunk. Consumer SaaS. Notion-style playfulness. Anything with gradients or glow.

---

## 03. Symbolic System

### Primary Mark — Compass / North

The compass is the primary identity mark. It is the only element that functions as a logo.

**Meaning:**
- Reference frame — Arbiter provides a stable coordinate system for infrastructure decisions
- Orchestration — directs workloads to the correct destination
- Orientation — the platform always knows where things should go
- Directional intelligence — not reactive, but navigational

**Usage:**
- Appears in the top-left of all product surfaces as the primary navigation anchor
- Used in loading states and system-level moments
- The wordmark "ARBITER" may appear alongside or below
- Never distorted, rotated beyond its intended orientation, or recolored outside the approved palette

---

### Secondary System — Semantic Glyphs

These are not competing logos. They are system primitives — semantic markers that carry operational meaning within the product UI and documentation.

**Fulcrum**
- Meaning: optimization equilibrium, carbon/cost balance
- Usage: appears adjacent to optimizer outputs, tradeoff visualizations, recommendation panels
- Never used as a standalone logo or brand mark

**Vector**
- Meaning: routing, orchestration flow, workload movement
- Usage: appears in routing decision panels, workload flow diagrams, the Intent-Aware Routing feature surface
- Directional by nature — always implies movement from A to B

**Reticle**
- Meaning: optimization lock, AI decision targeting, selection states
- Usage: appears in active recommendation states, policy evaluation results, optimizer targeting UI
- Implies precision and focus — used only when the system has made a decision

**Serif A**
- Meaning: editorial authority, institutional calmness
- Usage: documentation headers, ESG report covers, audit exports, legal/compliance surfaces
- Never used in product UI — belongs to the document layer only

---

### Symbolic Hierarchy — Summary

```
Level 1 — Brand Identity:    Compass / North
Level 2 — System Primitives: Fulcrum · Vector · Reticle · Serif A
Level 3 — Data Primitives:   Charts · Tables · Status indicators
```

Level 2 marks must never compete with Level 1. If a surface needs a logo, it gets the compass. If it needs semantic context, it gets the appropriate glyph — never both at the same scale.

---

## 04. Typography

### Typefaces

| Role | Typeface | Usage |
|------|----------|-------|
| Display / Editorial / Numerals | Fraunces (light 300) | Hero text, section titles, report covers, large numerals, savings figures |
| System / All UI | JetBrains Mono (400) | Labels, data values, status strings, timestamps, IDs, code, keys |

### Typography Philosophy

Sparse. Deliberate. Infrastructural. Premium. Calm.

- Type is never used decoratively
- Fraunces earns its weight — only at the largest scales, on the most important surfaces
- Mono faces dominate the product UI — this is an infrastructure tool, and the typography should feel like one
- Line-height is generous. Letter-spacing on mono faces is tight. Neither is ever pushed to extremes.

### Scale

```
Display:    Fraunces 300        — clamp(28px, 3vw, 48px), tracking -0.02em — page H1/H2
Italic:     Fraunces italic 400 — emphasis within display headings
Body:       Fraunces 300        — 17–18px, tracking -0.005em — secondary copy
Numerals:   Fraunces 300        — 22–48px, tabular-nums, tracking -0.02em — metrics, savings, CO₂e
Label:      JetBrains Mono 400  — 9–11px, uppercase, tracking 0.18em — keys, eyebrows, tags
Data:       JetBrains Mono 400  — 11–13px, tracking 0.04em — IDs, regions, model names, code
```

**Rule of thumb:** Fraunces for the human-readable narrative and numbers. JetBrains Mono for everything operational — keys, IDs, statuses, timestamps.

### Forbidden Typography Patterns

- IBM Plex Mono — not in the system; JetBrains Mono is the sole mono face
- Any sans-serif typeface (Inter, Roboto, SF Pro, Geist, etc.)
- Mixed serif and mono at the same visual weight on the same surface
- Italic Fraunces in product UI (editorial and heading emphasis only)
- Bold weight in data tables (use mono weight contrast instead)
- Centered body text in UI (editorial surfaces only)

---

## 05. Color System

### Palette

```
/* Surfaces */
Background Primary:    #070908   — page base surface
Background Secondary:  #0D1110   — card / panel
Background Tertiary:   #141917   — hover / nested panel

/* Lines */
Border:                #1F2622   — default border
Border Emphasis:       #2A332E   — emphasis border

/* Ink */
Text Primary:          #E8EEE9   — primary readable text
Text Secondary:        #B6BDB7   — supporting text
Text Tertiary:         #6B736D   — labels, de-emphasized
Text Disabled:         #3D433F   — disabled / axis labels

/* Signal */
Accent:                #7CFFB2   — phosphor green — live / optimal / decision only
Accent Dim:            #4EA878   — secondary accent, hover states
Warn:                  #FFB86B   — warnings, elevated variance
Danger:                #FF7A6B   — hard violations, demotion events
```

### Accent Usage Rules

Phosphor green (`#7CFFB2`) is the only chromatic color in the system. Its value comes from its rarity.

**Accent is permitted:**
- Live status dots and pulse rings
- The chosen / optimal route, value, or recommendation
- Progress completion indicators
- A single hero CTA per surface (one per view)
- Active navigation state (single element at a time)
- CO₂e savings indicators — the primary metric only

**Accent is forbidden:**
- As a decoration or hover background
- As a large fill
- In gradients
- On more than one element in the same visual group
- In charts as anything other than the optimised/hero series

---

## 06. Iconography

- Icons are monoline, geometric, and minimal
- Stroke weight: 1–1.5px
- No filled icons in data-dense UI
- Icons are always graphite; mint only on active/selected state
- Icon size: 14px in tables, 16px in navigation, 20px in empty states
- The semantic glyphs (Fulcrum, Vector, Reticle) are not icons — they are compositional elements and follow their own sizing rules

---

## 07. Logo Lockups

### Approved Combinations

```
[Compass mark] + ARBITER (mono, tracked out)
[Compass mark] alone (minimum 24px)
ARBITER alone (wordmark, minimum 80px width)
```

### Minimum Clear Space

Equal to the height of the compass mark on all sides.

### Forbidden Lockups

- Compass + any secondary glyph at equal scale
- Wordmark in Fraunces (it is always mono)
- Inverted mint-on-dark compass with white wordmark on a color background
- Compass at any size below 16px

---

## 08. Future Scaling Rules

As Arbiter extends to self-hosted enterprise, partner integrations, and white-label contexts:

1. The compass mark is the immovable anchor — partners may add their own mark alongside, never replace it
2. The secondary glyph system may expand (new primitives for new features) but must follow the same semantic-only rule — no new glyphs become logos
3. Typography may add a third mono face for specific terminal/embedded contexts, but Fraunces remains the sole serif
4. Color additions must be muted, single-axis (no hue rotation from the existing system), and must not compete with mint
5. Any surface built by a partner or integration must pass a restraint audit — if it looks like a consumer SaaS, it is non-compliant
