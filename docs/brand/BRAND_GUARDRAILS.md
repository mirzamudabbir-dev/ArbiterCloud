# ARBITER BRAND GUARDRAILS
## What Is Permitted. What Is Forbidden. What Must Never Drift.

---

## 01. Purpose of This Document

This document defines the operational constraints of the Arbiter identity system. It exists to prevent drift — the slow accumulation of exceptions that eventually makes a system unrecognizable.

Every item in the forbidden list exists because it has been considered and rejected, not because it was forgotten. When a designer or engineer encounters a situation not covered here, the default is restraint.

---

## 02. The Restraint Principle

The Arbiter identity derives its authority from what it withholds.

Every gradient, glow, playful illustration, or decorative element that does not appear in the product is a signal. That signal says: this system is serious. It does not need to perform.

When visual density is reduced, the elements that remain carry more weight. A single mint accent on a near-black surface communicates more than a colorful dashboard. This is the core bet of the identity.

**The restraint principle:** When in doubt, remove. When uncertain between two options, choose the quieter one.

---

## 03. Permitted — Visual

| Element | Permitted Form |
|---------|---------------|
| Backgrounds | #070908 (page) · #0D1110 (panel) · #141917 (nested) |
| Accent color | Phosphor green (#7CFFB2), one element per visual group only |
| Text colors | #E8EEE9 primary · #B6BDB7 secondary · #6B736D tertiary · #3D433F disabled |
| Borders | #1F2622 default · #2A332E emphasis · 1px · no radius above 4px on data elements |
| Warn color | #FFB86B — warnings and elevated variance only |
| Danger color | #FF7A6B — hard violations and demotion events only |
| Charts | #6B736D data lines · #7CFFB2 for the optimised/hero series only |
| Shadows | Subtle, dark — `0 1px 3px rgba(0,0,0,0.4)` maximum · inset highlight on primary button only |
| Corner radius | 2–6px on cards · 0 on tables and data rows |

---

## 04. Forbidden — Visual

The following are explicitly prohibited in all Arbiter product surfaces, marketing, and documentation design.

### Color
- Any gradient (linear, radial, mesh, or otherwise)
- Any glow or bloom effect on any element
- Purple, blue, teal, or any chromatic color outside the approved palette
- White backgrounds
- Light mode (Arbiter is dark-first; light mode is not part of the system)
- Mint as a background fill
- More than one mint element in the same visual group

### Typography
- Sans-serif typefaces of any kind (Inter, Roboto, SF Pro, Geist, Space Grotesk, etc.)
- IBM Plex Mono — not in the system; JetBrains Mono is the sole mono face
- Decorative or script typefaces
- Animated text other than monospace typewriter effects at approved speeds
- Bold weight for data values in tables
- Centered body text in UI (editorial surfaces only)

### Imagery & Illustration
- Abstract AI imagery (neural nets, particles, glowing orbs)
- Photographic backgrounds
- Human lifestyle photography in product UI
- Decorative illustrations
- Stock icon libraries with filled/colorful icons
- Emoji in product UI

### Motion
- Easing curves that overshoot or bounce
- Any animation above 600ms duration in UI transitions
- Looping decorative animations with no informational purpose
- Scroll-parallax effects on product surfaces
- Particle systems or generative visual effects

### Layout
- Full-bleed hero images in product UI
- Overlapping card layouts with drop shadows stacked more than 2 deep
- Asymmetric navigation (nav must anchor left or top, consistently)
- Floating action buttons
- Bottom navigation on desktop

---

## 05. Forbidden — Identity

- Using the Reticle, Vector, Fulcrum, or Serif A marks as standalone logos
- Placing any secondary glyph at the same visual weight as the compass mark
- Using the compass mark in a color other than `#E8EEE9` or `#7CFFB2` on dark backgrounds
- Wordmark set in Fraunces — always monospace
- Using "AI" in feature names (the product is infrastructure, not a chatbot)
- Taglines that use the words "smart", "intelligent", "powerful", or "next-generation"

---

## 06. Forbidden — Copy and Tone

Arbiter's written voice is operational, not marketing.

| Forbidden | Preferred |
|-----------|-----------|
| "Powerful AI optimization" | "Multi-objective workload optimizer" |
| "Smarter decisions" | "Confidence-weighted recommendations" |
| "We've got you covered" | "Recommendations are suppressed below 0.5 confidence" |
| "Seamless integration" | "SDK wraps the REST API; drop into existing pipelines" |
| "Unlock your potential" | (Never write this) |
| Exclamation marks in UI | Full stop or no punctuation |
| "Easy", "simple", "intuitive" | Describe the actual mechanic |

---

## 07. What Must Never Drift

These are the three identity pillars that, if lost, mean Arbiter no longer has a coherent identity:

### 1. Dark background
Arbiter is dark. Always. The base surface is `#070908` — not near-black approximations. A light-mode Arbiter is a different product. If a context demands a light surface (print, PDF report), use `#F4F4F0` parchment with graphite text and no accent.

### 2. JetBrains Mono in UI
The product interface speaks in JetBrains Mono exclusively. Fraunces is reserved for display headings, numerals, and editorial copy. IBM Plex Mono is not in the system. If any other typeface appears in UI, the system has drifted.

### 3. Accent scarcity
Phosphor green (`#7CFFB2`) means something only because it is rare. It signals: live, optimal, decided. If it appears on navigation items, chart fills, button hovers, and status badges simultaneously, it means nothing. One accent element per visual group. No exceptions.

---

## 08. Audit Checklist

Before shipping any new surface, page, or component, validate:

- [ ] Background is in the approved near-black range
- [ ] No gradients present anywhere
- [ ] Mint appears on at most one element per visual group
- [ ] All UI text is JetBrains Mono (Fraunces only for display headings and numerals)
- [ ] Fraunces is not used in any interactive UI element
- [ ] No sans-serif typeface present
- [ ] All animations are under 600ms and serve an informational purpose
- [ ] Status colors (green/amber/red) are used only for status, not decoration
- [ ] The compass mark is the only element functioning as a logo
- [ ] Secondary glyphs (if present) are at a lower visual weight than the compass
- [ ] Corner radii are 2–6px maximum on cards, 0 on data rows
- [ ] No glow, bloom, or shadow deeper than approved spec

A surface that fails any item above is not ready to ship.
