# Arbiter — Admin Panel + Invite System
## Claude Code Build Prompt

---

## Priming

Read these files before writing any code:
- CLAUDE.md
- docs/DESIGN.index.md
- docs/brand/COMPONENT_LANGUAGE.md
- docs/brand/BRAND_GUARDRAILS.md
- backend/app/api/v1/auth.py
- backend/app/models/tenant.py
- backend/app/models/user.py
- backend/app/core/auth.py
- backend/app/deps.py

Confirm you have read all files. Summarise the existing auth model,
role system, and tenant structure in 5 lines. No code yet.

---

## Part 1 — Backend: Invite System

### Files to create

```
backend/app/models/invite.py
backend/app/schemas/invite.py
backend/app/services/invite_service.py
backend/app/api/v1/admin.py
backend/app/db/migrations/XXX_add_invite_and_admin.py
```

### Files to extend

```
backend/app/api/router.py          # Register admin router
backend/app/api/v1/auth.py         # Add invite token check to register
backend/app/config.py              # Add ARBITER_INVITE_ONLY bool (default True)
```

### Spec

**`invite.py` ORM model:**
```python
class Invite:
    id: UUID
    tenant_id: UUID | None      # null = platform-level invite
    email: str | None           # pre-assigned email, optional
    token: str                  # unique, random, 32-char hex
    created_by: UUID            # admin user who generated it
    used_by: UUID | None        # user who consumed it
    used_at: datetime | None
    expires_at: datetime        # created_at + 7 days
    created_at: datetime
```

**`invite_service.py`:**
- `create_invite(admin_user, email=None) -> Invite`
  - Generates 32-char hex token
  - Stores in DB with 7-day expiry
  - Also stores token in Redis with TTL for fast validation
- `validate_invite(token) -> Invite | None`
  - Checks Redis first, then DB
  - Returns None if expired or already used
- `consume_invite(token, user_id) -> None`
  - Marks invite as used, sets used_by and used_at
  - Deletes from Redis
- `list_invites(page, limit) -> list[Invite]`
- `revoke_invite(token) -> None`

**`admin.py` endpoints:**

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/admin/invites` | Generate invite (body: `{email?: string}`) |
| GET | `/admin/invites` | List all invites (paginated, filterable by status: pending/used/expired) |
| DELETE | `/admin/invites/{token}` | Revoke invite |
| GET | `/admin/users` | List all users across all tenants |
| PATCH | `/admin/users/{id}` | Update user role or active status |
| GET | `/admin/tenants` | List all tenants with mode, plan, usage stats |
| PATCH | `/admin/tenants/{id}/mode` | Promote/demote tenant mode (audited) |
| GET | `/admin/system` | System health: DB, Redis, carbon feed, queue depth |
| GET | `/admin/audit` | Paginated audit log across all tenants |

All `/admin/*` endpoints require `role == "admin"`. Return 403 otherwise.
Use existing `deps.py` dependency injection pattern.
Every state-changing action writes to AuditLog.

**Extend `auth.py` register endpoint:**
- If `ARBITER_INVITE_ONLY=True`, require `invite_token` in request body
- Validate token via `invite_service.validate_invite()`
- If invalid or expired → 403 `"Registration is currently invite-only.
  Your invite link may have expired."`
- If valid → proceed with registration, then consume the invite
- If `ARBITER_INVITE_ONLY=False` → ignore invite token entirely

**Migration:**
- Create `invites` table
- Add index on `invites(token)` and `invites(email)`
- No hypertable needed

---

## Part 2 — Frontend: Admin Panel

### Files to create

```
frontend/src/routes/admin/
    index.tsx                  # Admin home — redirect to /admin/invites
    invites.tsx                # Invite management
    users.tsx                  # User management
    tenants.tsx                # Tenant management
    system.tsx                 # System health
    audit.tsx                  # Audit log viewer

frontend/src/components/admin/
    AdminLayout.tsx            # Admin shell with sub-navigation
    InviteRow.tsx              # Single invite row component
    SystemHealthCard.tsx       # Single service health indicator
```

### Files to extend

```
frontend/src/App.tsx                        # Add /admin routes with admin guard
frontend/src/components/layout/Sidebar.tsx  # Add Admin nav section (admin role only)
```

### Frontend spec

**Route guard:**
- All `/admin/*` routes check `user.role === "admin"`
- Non-admin users are redirected to `/` with no error message
- Guard is a reusable `<AdminRoute>` wrapper component

**`AdminLayout.tsx`:**
- Sub-navigation bar below the main sidebar for admin sections:
  `Invites · Users · Tenants · System · Audit`
- JetBrains Mono 10px uppercase tracked labels
- Active section gets `2px var(--accent)` underline
- Same design tokens as the rest of the app

**`invites.tsx`:**
- Top: "Generate Invite" form
  - Optional email field (if blank, invite works for anyone)
  - "Generate" button → calls `POST /admin/invites`
  - On success: shows the full invite URL in a copyable mono text field
    format: `https://[base-url]/register?invite=[token]`
  - URL auto-copied to clipboard on generation
- Below: invites table
  - Columns: email (or "open"), token (truncated), created, expires,
    status badge (pending / used / expired / revoked), used by, actions
  - Status badge colours: pending=accent / used=ink-3 / expired=ink-4 /
    revoked=danger
  - Actions column: "Revoke" button (ghost, danger on hover) — disabled
    if already used/expired
  - Polling every 60s

**`users.tsx`:**
- Table: name, email, tenant, role badge, last active, status (active/inactive)
- Role badge: admin=accent / engineer=ink-2 / esg_viewer=ink-3
- Inline role editor: click role badge → dropdown to change role
- Toggle active/inactive via a switch in the row
- Search bar (client-side filter by name or email)

**`tenants.tsx`:**
- Table: name, plan badge, mode badge, users count, workloads (30d),
  shadow savings (30d), confidence threshold, created date
- Plan badge: free=ink-3 / pro=ink-2 / enterprise=accent
- Mode badge: uses existing status badge component
- Click row → expanded detail panel below table showing full tenant config
- "Change mode" button opens a confirmation modal before calling
  `PATCH /admin/tenants/{id}/mode`
- Modal must show: current mode, target mode, warning that this is audited

**`system.tsx`:**
- 4-panel grid: Database · Redis · Carbon Feed · Queue
- Each panel: `SystemHealthCard` component
  - Service name (mono uppercase)
  - Status dot (green=healthy / amber=degraded / red=down)
  - Key metric (DB: response time / Redis: memory used /
    Carbon feed: last updated at / Queue: depth)
  - Last checked timestamp
- Auto-refresh every 30s
- If any service is degraded/down: banner at top of page in warn/danger color

**`audit.tsx`:**
- Table: timestamp, tenant, user, action, resource type, resource ID
- Filterable by: tenant (dropdown), action (text search), date range
- Timestamp in relative format ("2 min ago") with absolute on hover
- action column uses mono code style: `policy.created`, `mode.promoted`
- Paginated, 50 rows per page
- No delete or edit — read only

**Sidebar extension:**
- Add "Admin" section at the bottom of the sidebar
- Only visible if `user.role === "admin"`
- Single nav item: "Admin Panel" → `/admin/invites`
- Separator line above it

---

## Part 3 — First Admin Setup

Add a one-time seed script:

```
backend/scripts/create_admin.py
```

Usage:
```bash
python backend/scripts/create_admin.py \
  --email your@email.com \
  --password yourpassword
```

- Creates a tenant named "Platform Admin" if none exists
- Creates the user with `role=admin`
- Prints confirmation
- Fails gracefully if email already exists
- Never run in production without `--confirm` flag

---

## Build order

1. Backend invite model + migration
2. Backend invite service
3. Backend admin endpoints
4. Extend auth register with invite check
5. Frontend AdminRoute guard
6. Frontend AdminLayout + sidebar link
7. Frontend invites page
8. Frontend users page
9. Frontend tenants page
10. Frontend system health page
11. Frontend audit page
12. Seed script

Stop after each numbered step and confirm before continuing.

---

## Cross-cutting rules

- All admin endpoints require `role == "admin"` — no exceptions
- Every state-changing admin action writes to AuditLog with
  `triggered_by: "user_action"` and the admin's `user_id`
- All new frontend components follow COMPONENT_LANGUAGE.md exactly
- No sans-serif fonts, no gradients, no inline styles
- var(--accent) on at most one element per visual group
- Run `pnpm typecheck` after each frontend step
- Run `pytest backend/tests/` after each backend step

---

## Pre-commit checklist

- [ ] `ARBITER_INVITE_ONLY=true` in `.env.example`
- [ ] All admin endpoints return 403 for non-admin users
- [ ] Invite token is deleted from Redis on use
- [ ] Expired invites return 403 not 404
- [ ] Frontend admin routes redirect non-admins silently
- [ ] `pnpm typecheck test` passes
- [ ] Alembic migration runs clean on fresh DB
- [ ] `create_admin.py` script works end to end
- [ ] Commit message: `feat: admin panel and invite-only registration`
