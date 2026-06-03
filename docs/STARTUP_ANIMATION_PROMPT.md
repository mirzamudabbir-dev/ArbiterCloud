# Arbiter — Startup Animation + Login Page Updates
## Claude Code Build Prompt

---

## Priming

Read these files before writing any code:
- CLAUDE.md
- docs/brand/COMPONENT_LANGUAGE.md
- docs/brand/MOTION_SYSTEM.md
- docs/brand/BRAND_GUARDRAILS.md
- frontend/src/main.tsx
- frontend/src/App.tsx
- frontend/src/routes/auth/ (login and register pages)

Confirm you have read all files. No code yet.

---

## Part 1 — Startup Animation

### Files to create

```
frontend/src/components/startup/
    StartupAnimation.tsx       # Full-screen animation component
    useStartupAnimation.ts     # Hook — tracks if animation has played
```

### Files to extend

```
frontend/src/App.tsx           # Wrap app in startup animation gate
frontend/src/styles/globals.css # Add animation keyframes
```

### Spec

**Behaviour:**
- Plays once per session on first load only
- If user has already seen it this session (sessionStorage flag), skip
  directly to normal routing
- Total duration: 2800ms
- After completion, routes to wherever the user was going
  (login if unauthenticated, dashboard if authenticated)
- Respects `prefers-reduced-motion` — if enabled, skip animation
  entirely, go straight to routing

**Animation sequence (total 2800ms):**

```
0ms     — black screen (#070908)
0ms     — compass mark starts fade in (opacity 0 → 1, 600ms ease-out)
0ms     — compass mark starts scale in (scale 0.85 → 1.0, 600ms ease-out)
600ms   — needle sweep begins (0° → 360°, 1000ms, cubic-bezier(0.4,0,0.2,1))
800ms   — "ARBITER" wordmark fades in below mark (opacity 0 → 1, 400ms ease-out)
          Fraunces 300, 32px, #e8eee9, tracked -0.02em
1600ms  — corner brackets draw in (4 brackets, sequential, 80ms each, ease-out)
          top-left → top-right → bottom-left → bottom-right
2000ms  — hold for 400ms (everything visible, static)
2400ms  — entire screen fades out (opacity 1 → 0, 400ms ease-in)
2800ms  — animation complete, proceed to routing
```

**Compass mark:**
- Use /public/logo-mark.svg as an inline SVG
- Size: 120px × 120px centered on screen
- Color: #e8eee9
- The needle element gets the sweep animation applied to it
- transform-origin: center of the mark

**Needle sweep keyframes (add to globals.css):**
```css
@keyframes arbNeedleSweep {
  from { transform: rotate(0deg); }
  to   { transform: rotate(360deg); }
}

@keyframes arbFadeIn {
  from { opacity: 0; transform: scale(0.85); }
  to   { opacity: 1; transform: scale(1); }
}

@keyframes arbFadeOut {
  from { opacity: 1; }
  to   { opacity: 0; }
}

@keyframes arbBracketH {
  from { width: 0; }
  to   { width: 56px; }
}

@keyframes arbBracketV {
  from { height: 0; }
  to   { height: 56px; }
}

@media (prefers-reduced-motion: reduce) {
  * {
    animation-duration: 0.01ms !important;
    transition-duration: 0.01ms !important;
  }
}
```

**Corner brackets:**
- 2px thick, #7CFFB2 (accent)
- 56px length
- 60px inset from screen edges
- Draw in sequentially using animation-delay
- top-left: 0ms delay
- top-right: 80ms delay
- bottom-left: 160ms delay
- bottom-right: 240ms delay

**`useStartupAnimation.ts`:**
```typescript
// Returns: { shouldPlay: boolean, onComplete: () => void }
// shouldPlay: true if no "arbiter_startup_played" in sessionStorage
//             AND prefers-reduced-motion is false
// onComplete: sets sessionStorage flag, triggers routing
```

**`StartupAnimation.tsx`:**
- Full-screen fixed overlay, z-index 9999
- Background: #070908
- Centered flex layout
- Compass mark + wordmark stacked vertically, gap 24px
- Corner brackets absolutely positioned
- Calls onComplete callback when animation sequence ends
- Uses CSS animations only — no JS animation libraries
- No sound

**App.tsx integration:**
```typescript
// Before rendering routes, check useStartupAnimation
// If shouldPlay → render <StartupAnimation onComplete={...} />
// If not → render routes normally
```

---

## Part 2 — Login Page Updates

### Files to extend

```
frontend/src/routes/auth/login.tsx
frontend/src/routes/auth/register.tsx
```

### Spec

**Back link — both login and register pages:**

Position: top-left corner, absolute, outside the form card.

```
← arbitercloud.com
```

Style:
```
font-family: JetBrains Mono
font-size: 11px
color: var(--ink-3)          — #6b736d
text-decoration: none
letter-spacing: 0.08em
position: absolute
top: 32px
left: 40px

hover: color var(--ink-2), transition 120ms
```

Behaviour:
- Links to `https://arbitercloud.com`
- Opens in same tab (not `target="_blank"`)
- Arrow is a plain `←` character, not an icon

**Login page — additional update:**

Below the login form, add a single line:

```
Don't have an account? Request access →
```

Style:
```
JetBrains Mono 11px
color: var(--ink-3)
text-align: center
margin-top: 16px
"Request access →" is a link to /register
hover: color var(--ink-2), 120ms
```

**Register page — additional update:**

Below the register form, add:

```
Already have an account? Sign in →
```

Same style as above. "Sign in →" links to /login.

---

## Build order

1. Add keyframes to globals.css
2. Build useStartupAnimation.ts hook
3. Build StartupAnimation.tsx component
4. Integrate into App.tsx
5. Test animation plays once, skips on reload
6. Test prefers-reduced-motion skips animation
7. Add back link to login page
8. Add back link to register page
9. Add cross-links between login and register

Stop after step 4 and show me what the animation looks like
before continuing to login page updates.

---

## Rules

- CSS animations only — no Framer Motion, no GSAP, no JS animation libs
- Animation plays once per session — never on every page load
- prefers-reduced-motion must be respected — non-negotiable
- Back link uses exact URL:
  https://arbitercloud.com
- No logic changes to auth flow — styling and additions only
- Run pnpm typecheck after each step
- Commit message: `feat: startup animation and login page updates`

---

## Pre-commit checklist

- [ ] Animation plays once on fresh session load
- [ ] Animation does not play on page refresh within same session
- [ ] prefers-reduced-motion skips animation entirely
- [ ] Back link present on both login and register pages
- [ ] Back link points to correct landing page URL
- [ ] Cross-links between login and register work
- [ ] No TypeScript errors
- [ ] pnpm typecheck test passes
