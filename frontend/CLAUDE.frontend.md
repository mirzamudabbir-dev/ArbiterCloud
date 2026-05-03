# Frontend — CLAUDE.md

Loads when working in `frontend/`. Adds frontend-specific rules to the root `@CLAUDE.md`.

---

## Frontend stack specifics

- React 18 with TypeScript strict mode. No JS files.
- Vite for dev/build.
- TanStack Query for all server state. No Redux, no Zustand for server data. Zustand is fine for purely local UI state.
- Tailwind for styling. No CSS-in-JS, no styled-components.
- Recharts for charts. No D3 directly unless Recharts cannot do it.
- React Router v6.
- Forms: react-hook-form + zod.
- Code editor (for policy YAML): `@uiw/react-codemirror`.

---

## Type safety

- Generated types from the backend OpenAPI spec live in `src/types/api.ts` and are regenerated via `pnpm gen:api`.
- Never hand-write API response types. If you need a derived type, build it from the generated one with `Pick`, `Omit`, etc.
- `tsconfig.json` runs in strict mode with `noUncheckedIndexedAccess: true`. Respect it.
- No `any`. No `as` casts unless interfacing with an untyped library and there's a comment explaining why.

---

## Component rules

- Components live in `src/components/` grouped by domain (`charts/`, `tables/`, `forms/`, `layout/`, `mode-banner/`).
- Routes live in `src/routes/` matching the URL hierarchy.
- One component per file. File name matches component name in PascalCase.
- Components are functional with hooks. No class components.
- Props are typed with an exported interface named `<ComponentName>Props`.
- No prop drilling beyond two levels — lift to TanStack Query or to context.

---

## Styling rules

- Tailwind utility classes only. No `style={{}}` props except for dynamic values (chart sizes, calculated positions).
- Theme tokens (colors, spacing, typography) defined in `tailwind.config.ts`. Use them.
- Aesthetic: clean, minimal, FinOps tool. Think Vantage, Linear, Statsig — not Watershed or Persefoni. Avoid green-everywhere "sustainability" cliché. Carbon savings are presented in the same visual register as cost savings.
- Dark mode supported from day one. Use Tailwind's `dark:` variants throughout.

---

## Data fetching rules

- All server data goes through TanStack Query.
- Query keys are tuples starting with the resource: `['workloads', { status, page }]`, `['workloads', id]`, `['workloads', id, 'recommendation']`.
- Mutations invalidate the right query keys. Use the `onSuccess` invalidation pattern.
- Errors are caught at the component level via TanStack Query's `error` state. Display via the shared `<ErrorBoundary>` component.
- No `fetch` calls outside `src/lib/api.ts`.

---

## Operational mode UI

- The current operational mode is **always visible** in the top bar via `<ModeBanner />`. This is required, not optional.
- Actions that the current mode forbids (e.g., "Apply recommendation" in shadow mode) are visibly disabled with a tooltip explaining why and a link to mode promotion.
- Mode promotion is accessed only from `/settings`. It opens a confirmation modal that explains the consequences of the new mode in plain language.

---

## Validation page is mandatory

The `/validation` route is the principle-#4 surface. It is reachable from the main nav, never feature-flagged, never paywalled. It shows:

1. Rolling 30-day variance distribution histogram.
2. By-class variance table.
3. By-model variance table.
4. A clear methodology link to `docs/METHODOLOGY.md`.

Never propose hiding, gating, or redesigning this page to be less prominent.

---

## Accessibility

- All interactive elements are keyboard-reachable.
- Focus states visible (Tailwind `focus-visible:` utilities).
- Forms use proper labels (`<label htmlFor>`) — never placeholder-as-label.
- Color is never the only signal. Pair with icons or text.
- Charts include data tables as accessible alternatives.

---

## Testing rules

- Vitest + React Testing Library.
- Test behavior, not implementation. Query by role and accessible name, not test IDs unless absolutely necessary.
- Mock the API at the `lib/api.ts` boundary using MSW (mock service worker).
- Snapshot tests only for stable, semantically-meaningful outputs (e.g., a generated PDF download URL pattern). Never snapshot whole component trees.
