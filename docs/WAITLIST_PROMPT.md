# Arbiter — Waitlist System + CORS + Domain Ready
## Claude Code Build Prompt

---

## Priming

Read these files before writing any code:
- CLAUDE.md
- docs/DESIGN.index.md
- backend/app/config.py
- backend/app/api/router.py
- backend/app/api/v1/admin.py  (from ADMIN_PANEL_PROMPT build)
- backend/app/main.py          (check existing CORS setup)
- frontend/src/routes/admin/invites.tsx

Confirm you have read all files. Summarise the existing CORS
configuration and admin panel structure in 3 lines. No code yet.

---

## Part 1 — Backend: Waitlist Endpoint

### Files to create

```
backend/app/models/waitlist.py
backend/app/schemas/waitlist.py
backend/app/services/waitlist_service.py
backend/app/api/v1/waitlist.py
backend/app/db/migrations/XXX_add_waitlist.py
```

### Files to extend

```
backend/app/api/router.py      # Register waitlist router
backend/app/config.py          # Add CORS origins config
backend/app/main.py            # Update CORS middleware
```

### Spec

**`waitlist.py` ORM model:**
```python
class WaitlistEntry:
    id: UUID
    email: str                  # unique
    status: Literal[
        "pending",              # just signed up
        "invited",              # invite sent
        "registered",           # converted to user
        "rejected"              # declined
    ]
    source: str                 # "landing_page", "direct", "referral"
    notes: str | None           # admin notes
    invited_at: datetime | None
    registered_at: datetime | None
    created_at: datetime
```

**`waitlist_service.py`:**
- `add_to_waitlist(email, source) -> WaitlistEntry`
  - If email already exists → return existing entry, no error
  - If email already registered as a user → return
    `{"status": "already_registered"}`
  - Writes to DB
- `list_waitlist(status_filter, page, limit) -> list[WaitlistEntry]`
- `update_status(id, status, notes) -> WaitlistEntry`
- `convert_to_invite(id) -> Invite`
  - Creates an invite for this email via invite_service
  - Updates waitlist entry status to "invited"
  - Returns the invite token

**`waitlist.py` endpoints (public — no auth required):**

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/waitlist` | Submit email to waitlist |

Request body:
```json
{ "email": "user@company.com", "source": "landing_page" }
```

Response (always 200 — never reveal if email exists):
```json
{ "message": "You're on the list. We'll be in touch." }
```

Rate limit: 3 requests per IP per hour (use Redis counter).
Validate email format — return 422 if invalid.
No authentication required — this is a public endpoint.

**Admin waitlist endpoints (add to existing admin.py):**

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/admin/waitlist` | List waitlist (filterable by status) |
| PATCH | `/admin/waitlist/{id}` | Update status or notes |
| POST | `/admin/waitlist/{id}/invite` | Convert to invite + send link |
| DELETE | `/admin/waitlist/{id}` | Remove entry |

**CORS configuration update:**

In `config.py`, update `cors_origins` to support multiple environments:

```python
cors_origins: list[str] = Field(default=[
    "http://localhost:5173",
    "http://localhost:3000",
    "https://mirzamudabbir-dev.github.io",
])

# Additional origins from env var (comma-separated)
# CORS_EXTRA_ORIGINS=https://arbitercloud.com,https://app.arbitercloud.com
cors_extra_origins: str = ""

@property
def all_cors_origins(self) -> list[str]:
    extra = [o.strip() for o in self.cors_extra_origins.split(",") if o.strip()]
    return self.cors_origins + extra
```

In `main.py`, use `settings.all_cors_origins` for the CORS middleware.

This way:
- GitHub Pages works now
- When you get a domain, add it to `CORS_EXTRA_ORIGINS` in `.env`
- No code changes needed for domain migration

**Migration:**
- Create `waitlist` table
- Unique index on `waitlist(email)`
- Index on `waitlist(status)`

---

## Part 2 — Admin Panel: Waitlist Section

### Files to create

```
frontend/src/routes/admin/waitlist.tsx
```

### Files to extend

```
frontend/src/routes/admin/AdminLayout.tsx  # Add Waitlist tab
frontend/src/App.tsx                       # Add /admin/waitlist route
```

### Spec

**`waitlist.tsx`:**

Stats row at top (4 stat panels):
- Total signups
- Pending (not yet actioned)
- Invited (invite sent, not registered)
- Converted (registered)

Waitlist table:
- Columns: email, source badge, status badge, signed up (relative time),
  notes (truncated, click to expand), actions
- Status badge colours:
  pending=warn / invited=accent / registered=ink-3 / rejected=danger
- Source badge: mono 9px, ink-4 — "landing page" / "direct" / "referral"
- Actions per row:
  - "Invite →" button (ghost, accent on hover) — only for pending entries
    - Calls `POST /admin/waitlist/{id}/invite`
    - On success: shows the generated invite URL in a copyable field
      inline in the row (same pattern as invites page)
    - Row status updates to "invited" immediately
  - "Reject" button (ghost, danger on hover) — only for pending entries
  - "Notes" button — opens inline text field to add admin notes
- Filterable by status via tab bar:
  `All · Pending · Invited · Converted · Rejected`
- Polling every 60s

AdminLayout tab order:
`Invites · Waitlist · Users · Tenants · System · Audit`

---

## Part 3 — Landing Page JavaScript Snippet

This is NOT a Claude Code task — it is a manual change to your
GitHub Pages HTML file.

After backend is deployed, add this script to your landing page
`index.html` before the closing `</body>` tag:

```html
<script>
  const ARBITER_API = 'https://YOUR-DEPLOYED-BACKEND-URL';

  const form = document.querySelector('#shadow-mode-form');
  const emailInput = document.querySelector('#email-input');
  const submitBtn = document.querySelector('#shadow-mode-btn');

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();

      const email = emailInput?.value?.trim();
      if (!email) return;

      submitBtn.disabled = true;
      submitBtn.textContent = 'Joining...';

      try {
        const res = await fetch(`${ARBITER_API}/api/v1/waitlist`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ email, source: 'landing_page' })
        });

        if (res.ok || res.status === 200) {
          form.innerHTML = `
            <p style="
              font-family: 'JetBrains Mono', monospace;
              font-size: 12px;
              color: #7cffb2;
              letter-spacing: 0.08em;
            ">
              You're on the list. We'll be in touch.
            </p>
          `;
        } else {
          submitBtn.disabled = false;
          submitBtn.textContent = 'Run Shadow Mode';
          emailInput.style.borderColor = '#ff7a6b';
        }
      } catch (err) {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Run Shadow Mode';
      }
    });
  }
</script>
```

Replace `YOUR-DEPLOYED-BACKEND-URL` with your actual backend URL.
Replace `#shadow-mode-form`, `#email-input`, `#shadow-mode-btn` with
the actual IDs or selectors in your landing page HTML.

---

## Part 4 — Domain Migration Guide

Save this for when you purchase a domain. No action needed now.

### DNS records to add

```
# Landing page → root domain
Type: CNAME
Name: @  (or arbitercloud.com)
Value: mirzamudabbir-dev.github.io

# Web app → app subdomain
Type: CNAME
Name: app
Value: your-frontend.vercel.app (or fly.dev URL)

# Backend API → api subdomain
Type: CNAME
Name: api
Value: your-backend.fly.dev
```

### GitHub Pages custom domain
1. Repo Settings → Pages → Custom domain → `arbitercloud.com`
2. Add file `CNAME` to repo root containing: `arbitercloud.com`
3. Enable "Enforce HTTPS"

### Fly.io custom domain
```bash
fly certs add api.arbitercloud.com
# Follow DNS verification instructions
```

### Vercel custom domain
Dashboard → Project → Settings → Domains → Add `app.arbitercloud.com`

### Environment variable updates (no code changes needed)
```env
# backend/.env — add when domain is ready
CORS_EXTRA_ORIGINS=https://arbitercloud.com,https://app.arbitercloud.com

# frontend/.env — update API base URL
VITE_API_URL=https://api.arbitercloud.com
```

### Landing page update
Change `ARBITER_API` in the script from Fly.io URL to:
```javascript
const ARBITER_API = 'https://api.arbitercloud.com';
```

That's the only change needed on the landing page when domain is ready.

---

## Build order

1. Waitlist ORM model + migration
2. Waitlist service
3. Public `/waitlist` POST endpoint
4. Admin waitlist endpoints (extend admin.py)
5. CORS config update
6. Frontend waitlist page
7. Add Waitlist tab to AdminLayout
8. Manually add JS snippet to landing page after deployment

Stop after step 5 and confirm CORS is working before
continuing to frontend.

---

## Cross-cutting rules

- `/waitlist` POST is fully public — no auth, no tenant scope
- Always return 200 from public endpoint — never reveal if email exists
- Rate limit is enforced via Redis — use existing Redis connection
- CORS update must not break existing localhost development
- Admin waitlist endpoints require `role == "admin"`
- All state changes write to AuditLog
- Run `pnpm typecheck` after each frontend step
- Run `pytest backend/tests/` after each backend step

---

## Pre-commit checklist

- [ ] `POST /waitlist` returns 200 for valid email
- [ ] `POST /waitlist` returns 422 for invalid email format
- [ ] Rate limiting works (3 req/IP/hour)
- [ ] GitHub Pages origin allowed in CORS
- [ ] `CORS_EXTRA_ORIGINS` env var works for future domains
- [ ] Admin waitlist page shows pending signups
- [ ] "Invite →" generates and displays invite URL inline
- [ ] Waitlist entry status updates correctly
- [ ] Migration runs clean
- [ ] `pnpm typecheck test` passes
- [ ] Commit message: `feat: waitlist system and cors domain support`
