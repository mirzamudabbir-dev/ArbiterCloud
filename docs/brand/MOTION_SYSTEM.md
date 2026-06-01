# ARBITER MOTION SYSTEM
## Computational Motion Standards — v1.0

---

## 01. Motion Philosophy

Arbiter's motion is not expressive. It is computational.

Motion in this system communicates one thing: the system is processing, responding, and orienting the user. It does not delight. It does not perform. It does not call attention to itself.

The reference frame is instrumentation — the subtle needle movement of an analog gauge, the sequential illumination of a readout, the measured redraw of a terminal screen. Motion that feels like something is calculating, not something is animating.

**Core axiom:** If the user notices the animation, it is probably wrong.

---

## 02. Motion Attributes

| Attribute | Definition |
|-----------|------------|
| Slow | Nothing moves at consumer-app speed. Default durations are longer than convention. |
| Restrained | Low amplitude. Elements move short distances. Nothing overshoots. |
| Ambient | Background processes animate at near-imperceptible rates. |
| Computational | Motion suggests calculation, not choreography. |
| Intentional | Every animated element carries information. No decorative motion. |
| Low amplitude | Transforms are small: 4–8px translate, 0.02–0.05 opacity shifts for ambient. |

---

## 03. Duration Standards

```
Micro (state change):        80–120ms    — toggle, checkbox, radio
Short (component):           160–220ms   — dropdown open, tooltip appear
Medium (panel/page):         280–380ms   — sidebar expand, modal enter
Long (data load):            400–600ms   — chart render, table populate
Ambient (background):        2000–8000ms — breathing, scanning, idle states
```

Nothing in UI transitions should exceed 600ms. Ambient animations (background processes, idle states) operate on their own longer clock and are exempt from the 600ms rule — but they must remain at low amplitude.

---

## 04. Easing Standards

```
Default UI:     cubic-bezier(0.25, 0.1, 0.25, 1.0)   — standard ease, no overshoot
Enter:          cubic-bezier(0.0, 0.0, 0.2, 1.0)     — decelerate in, settle
Exit:           cubic-bezier(0.4, 0.0, 1.0, 1.0)     — accelerate out, leave quickly
Data update:    cubic-bezier(0.4, 0.0, 0.6, 1.0)     — symmetric, measured
```

**Forbidden easing:**
- `cubic-bezier` values that produce overshoot (y > 1.0 or y < 0.0)
- Spring physics with bounce
- `ease-in-out` on data elements (too expressive)
- Linear on anything visible to the user (too mechanical, wrong kind of mechanical)

---

## 05. Motion Patterns

### 05.1 Data Entry — Table Rows

When new data rows appear (workload submitted, recommendation ready):

```css
@keyframes row-enter {
  from {
    opacity: 0;
    transform: translateY(4px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
duration: 180ms
easing: cubic-bezier(0.0, 0.0, 0.2, 1.0)
stagger: 40ms per row (max 5 rows staggered, remainder appear instantly)
```

### 05.2 Status Change — Badges and Indicators

When a status changes (shadow → advisory, variance threshold crossed):

```css
transition: background-color 200ms cubic-bezier(0.25, 0.1, 0.25, 1.0),
            color 200ms cubic-bezier(0.25, 0.1, 0.25, 1.0);
```

No scale transform on status changes. Color transition only.

### 05.3 Panel and Sidebar Expansion

```css
transition: width 320ms cubic-bezier(0.0, 0.0, 0.2, 1.0),
            opacity 200ms cubic-bezier(0.0, 0.0, 0.2, 1.0);
```

Content inside a panel fades in after the panel has finished expanding — not simultaneously.

### 05.4 Chart Rendering

Charts draw once, on mount. They do not animate on data update (values update in place with a color transition only).

Initial draw:
```
Line charts: path stroke-dashoffset animation, 400ms, ease-out
Bar charts: height from 0, 320ms, ease-out, no stagger
Gauge/arc: stroke-dashoffset, 500ms, ease-out
```

After initial mount, chart axes and lines are static. Only data point values animate on update, and only via opacity: `120ms, ease`.

### 05.5 SSE / Live Data Updates

When new data arrives via Server-Sent Events (carbon intensity, live metrics):

- Values update with a brief highlight: `background-color` flash to `rgba(124, 255, 178, 0.08)` (accent at 8% opacity), then back to transparent over `800ms`
- No layout shift
- No number roll animations — values update in place

### 05.6 Loading States

Arbiter does not use spinner animations. Loading states use a horizontal scan line:

```css
@keyframes scan {
  0%   { transform: translateX(-100%); opacity: 0.4; }
  50%  { opacity: 0.6; }
  100% { transform: translateX(100%); opacity: 0.4; }
}
duration: 2400ms
easing: linear
color: rgba(124, 255, 178, 0.15) — accent at 15% opacity
```

This runs across skeleton placeholder elements (graphite rectangles at the expected content dimensions).

### 05.7 Compass Mark — Idle Animation

The compass mark in the navigation may have a subtle idle rotation:

```css
@keyframes compass-orient {
  0%   { transform: rotate(0deg); }
  15%  { transform: rotate(2deg); }
  85%  { transform: rotate(-1deg); }
  100% { transform: rotate(0deg); }
}
duration: 8000ms
easing: cubic-bezier(0.4, 0.0, 0.6, 1.0)
iteration: infinite
```

This should be imperceptible at normal viewing distance. If the user can clearly see the compass rotating, the amplitude is too high.

### 05.8 Modal and Overlay Entry

```css
Backdrop: opacity 0 → 0.7, 200ms, ease
Panel:    opacity 0 → 1, translateY(8px) → translateY(0), 280ms, ease-out
```

Exit is the reverse at 60% of the enter duration (faster exits feel respectful of the user's time).

---

## 06. Ambient System

Certain background elements operate on ambient timescales to suggest that the platform is alive and processing:

- **Grid intensity indicators:** color transitions between update cycles (5-minute intervals) — 3000ms transition
- **Mode banner pulse:** a very subtle opacity oscillation (0.85 → 1.0 → 0.85) on the operational mode indicator — 4000ms cycle, only when mode is "autonomous"
- **Validation variance bars:** smooth interpolation as new variance records arrive — 1200ms transition

Ambient animations must never draw the eye. They exist at the periphery of attention.

---

## 07. Forbidden Motion

- Any animation using spring physics with overshoot or bounce
- Page transitions that move content horizontally (Arbiter does not feel like a mobile app)
- Particles, generative systems, or procedural motion of any kind
- Hero animations that play on every page load (loading states are scanning, not choreographed)
- Number counter animations (digits rolling up) — values update in place
- Hover effects that scale elements above 1.02
- Any motion that causes layout reflow (always use transform and opacity)
- Looping decorative animations with no data or state meaning
- Confetti, celebration, or success animations

---

## 08. Reduced Motion

All animations must respect `prefers-reduced-motion`:

```css
@media (prefers-reduced-motion: reduce) {
  * {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

The exception is SSE data update highlights — these may remain at 200ms even under reduced motion, as they carry informational content (the user needs to know data changed).
