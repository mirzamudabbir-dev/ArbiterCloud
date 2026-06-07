# Arbiter — Post-Build Launch Plan
## From Local to Live

---

## Overview

This document covers everything needed to go from a working local
build to a live, deployed, invite-only product with a custom domain,
connected landing page, and first design partner onboarded.

Do these in order. Each step depends on the previous.

---

## Phase 1 — Pre-Deploy Checklist

Before touching any deployment, confirm locally:

- [ ] `docker compose up -d` starts Postgres + Redis cleanly
- [ ] `alembic upgrade head` runs all migrations with no errors
- [ ] `uvicorn app.main:app --reload` starts backend cleanly
- [ ] `pnpm dev` starts frontend cleanly
- [ ] Login and register work end to end
- [ ] Admin panel accessible at `/admin` after seeding admin user
- [ ] Invite generation works — link produced and copyable
- [ ] Waitlist endpoint responds at `POST /api/v1/waitlist`
- [ ] Startup animation plays once and routes to login
- [ ] `pnpm typecheck` passes with zero errors
- [ ] `pytest backend/tests/` passes with zero failures
- [ ] `ARBITER_INVITE_ONLY=true` is set in `.env`
- [ ] `.env.example` exists with all vars redacted

---

## Phase 2 — Backend Deployment (Fly.io)

### 2.1 Install Fly CLI
```bash
brew install flyctl
fly auth login
```

### 2.2 Launch the backend app
```bash
cd backend
fly launch
# App name: arbiter-api
# Region: pick closest to your users (lhr for EU, iad for US)
# Do NOT deploy yet when prompted
```

### 2.3 Set environment variables
```bash
fly secrets set DATABASE_URL="postgresql+asyncpg://..."
fly secrets set REDIS_URL="rediss://..."
fly secrets set SECRET_KEY="$(openssl rand -hex 32)"
fly secrets set JWT_SECRET_KEY="$(openssl rand -hex 32)"
fly secrets set ARBITER_INVITE_ONLY="true"
fly secrets set CORS_EXTRA_ORIGINS="https://mirzamudabbir-dev.github.io"
fly secrets set APP_ENV="production"
```

### 2.4 Provision Postgres on Fly
```bash
fly postgres create --name arbiter-db
fly postgres attach arbiter-db
# This auto-sets DATABASE_URL
```

### 2.5 Provision Redis on Fly (or use Upstash)
Option A — Upstash (recommended, free tier):
- Go to upstash.com → New database → copy Redis URL
```bash
fly secrets set REDIS_URL="rediss://..."
```

Option B — Fly Redis:
```bash
fly redis create --name arbiter-redis
```

### 2.6 Deploy
```bash
fly deploy
```

### 2.7 Run migrations on production
```bash
fly ssh console
cd /app
alembic upgrade head
exit
```

### 2.8 Seed your admin account
```bash
fly ssh console
cd /app
python scripts/create_admin.py \
  --email your@email.com \
  --password yourpassword \
  --confirm
exit
```

### 2.9 Verify backend is live
```bash
curl https://arbiter-api.fly.dev/api/v1/health
# Should return 200
```

Note your backend URL: `https://arbiter-api.fly.dev`

---

## Phase 3 — Frontend Deployment (Vercel)

### 3.1 Push frontend to GitHub
Make sure your repo is pushed to GitHub.

### 3.2 Connect to Vercel
- Go to vercel.com → New Project → Import your repo
- Set root directory to `frontend`
- Framework: Vite

### 3.3 Set environment variables in Vercel
```
VITE_API_URL=https://arbiter-api.fly.dev
```

### 3.4 Deploy
Vercel deploys automatically on push.

Note your frontend URL: `https://arbiter-xyz.vercel.app`

### 3.5 Update CORS on backend
```bash
fly secrets set CORS_EXTRA_ORIGINS="https://mirzamudabbir-dev.github.io,https://arbiter-xyz.vercel.app"
fly deploy
```

### 3.6 Verify frontend is live
- Open `https://arbiter-xyz.vercel.app`
- Startup animation should play
- Login page should load
- `← arbitercloud.com` back link should be visible

---

## Phase 4 — Connect Landing Page to Backend

### 4.1 Update the JS snippet in landing page HTML
Open `ArbiterCloud-LandingPage/index.html` and update:
```javascript
const ARBITER_API = 'https://arbiter-api.fly.dev';
```

Also update the Sign in and Run Shadow Mode button links:
- Sign in → `https://arbiter-xyz.vercel.app/login`
- Run Shadow Mode → `https://arbiter-xyz.vercel.app/register`

### 4.2 Test the waitlist form
- Go to your landing page
- Submit an email
- Check admin panel at `/admin/waitlist` — entry should appear

### 4.3 Test sign in redirect
- Click "Sign in →" on landing page
- Should redirect to the login page of the web app

---

## Phase 5 — Admin Panel Setup

### 5.1 Log in as admin
- Go to `https://arbiter-xyz.vercel.app/login`
- Login with the admin credentials from Phase 2.8
- You should see the Admin section in the sidebar

### 5.2 Verify admin sections work
- [ ] `/admin/invites` — invite generation works
- [ ] `/admin/waitlist` — waitlist entries visible
- [ ] `/admin/users` — your admin account visible
- [ ] `/admin/tenants` — your tenant visible
- [ ] `/admin/system` — all services green
- [ ] `/admin/audit` — audit log populating

### 5.3 Generate your first test invite
- Go to `/admin/invites`
- Click Generate
- Copy the invite URL
- Open in incognito → register with a test account
- Confirm the test account lands in shadow mode

---

## Phase 6 — Custom Domain (arbitercloud.com)

Do this when you purchase the domain. Skip until then.

### 6.1 Purchase domain
Recommended: Cloudflare Registrar (cheapest, best DNS management)

### 6.2 DNS records to add in Cloudflare

| Type | Name | Value | Purpose |
|------|------|-------|---------|
| CNAME | `@` | `mirzamudabbir-dev.github.io` | Landing page |
| CNAME | `app` | `arbiter-xyz.vercel.app` | Web app |
| CNAME | `api` | `arbiter-api.fly.dev` | Backend API |

### 6.3 GitHub Pages — custom domain
- Repo Settings → Pages → Custom domain → `arbitercloud.com`
- Add file `CNAME` to repo root: `arbitercloud.com`
- Enable Enforce HTTPS

### 6.4 Vercel — custom domain
- Vercel Dashboard → Project → Settings → Domains
- Add `app.arbitercloud.com`
- Vercel will verify via DNS automatically

### 6.5 Fly.io — custom domain
```bash
fly certs add api.arbitercloud.com
# Follow the DNS verification steps Fly provides
```

### 6.6 Update environment variables

Backend:
```bash
fly secrets set CORS_EXTRA_ORIGINS="https://arbitercloud.com,https://app.arbitercloud.com"
fly deploy
```

Frontend (Vercel):
```
VITE_API_URL=https://api.arbitercloud.com
```
Redeploy Vercel after updating.

### 6.7 Update landing page JS snippet
```javascript
const ARBITER_API = 'https://api.arbitercloud.com';
```
Update Sign in and Run Shadow Mode links:
- `https://app.arbitercloud.com/login`
- `https://app.arbitercloud.com/register`

### 6.8 Update startup animation back link
In `frontend/src/routes/auth/login.tsx` and `register.tsx`:
Change `href` from GitHub Pages URL to `https://arbitercloud.com`
Redeploy Vercel.

### 6.9 Verify everything works on the domain
- [ ] `arbitercloud.com` loads the landing page
- [ ] `app.arbitercloud.com` loads the web app with startup animation
- [ ] `api.arbitercloud.com/api/v1/health` returns 200
- [ ] Waitlist form on landing page submits successfully
- [ ] Sign in redirects correctly
- [ ] HTTPS working on all three domains

---

## Phase 7 — First Design Partner Onboarding

### 7.1 Before reaching out
- [ ] Backend live and stable for 24h
- [ ] Frontend live and accessible
- [ ] You have personally tested the full flow end to end
- [ ] Shadow mode works and shows savings data with test workloads
- [ ] Admin panel working

### 7.2 Generate their invite
- Go to `/admin/invites`
- Enter their email in the optional email field
- Click Generate
- Copy the invite URL
- Send it to them directly (email or DM)

Message to send:
```
Here's your early access link to Arbiter:
[invite URL]

It expires in 7 days. Once you register you'll be in shadow
mode — Arbiter will observe your workloads and show you what
it would have saved, with zero configuration risk.

Connect via the Python SDK:
pip install arbiter-sdk

I'll send you the quick start doc separately.
Let me know when you're in.
```

### 7.3 Monitor their onboarding
- Watch `/admin/users` for their registration
- Watch `/admin/tenants` for their tenant activity
- Watch `/admin/audit` for their first workload submission
- Check `/admin/system` stays green under load

### 7.4 First week check-in
- Review their shadow savings data together
- Note any data request responses (low confidence workloads)
- Collect feedback on the dashboard and SDK
- Log all feedback for product iteration

---

## Phase 8 — Ongoing Operations

### Monitoring
- Fly.io dashboard — backend health, memory, CPU
- Vercel dashboard — frontend deploy status
- `/admin/system` — service health daily check
- Set up Sentry alerts for unhandled backend errors

### Backups
```bash
# Fly.io Postgres — enable daily snapshots
fly postgres config update arbiter-db --snapshot-retention 7
```

### Updating the app
```bash
# Backend
git push → fly deploy

# Frontend
git push → Vercel auto-deploys
```

### Rotating secrets
```bash
fly secrets set SECRET_KEY="$(openssl rand -hex 32)"
fly secrets set JWT_SECRET_KEY="$(openssl rand -hex 32)"
fly deploy
```

### Adding a new design partner
1. Go to `/admin/invites`
2. Generate invite with their email
3. Send them the link
4. Monitor their onboarding in `/admin/users`

### Opening registration (when ready)
```bash
fly secrets set ARBITER_INVITE_ONLY="false"
fly deploy
```

---

## Checklist Summary

| Phase | What | Done |
|-------|------|------|
| 1 | Local pre-deploy checklist | [ ] |
| 2 | Backend on Fly.io | [ ] |
| 3 | Frontend on Vercel | [ ] |
| 4 | Landing page connected | [ ] |
| 5 | Admin panel verified | [ ] |
| 6 | Custom domain (arbitercloud.com) | [ ] |
| 7 | First design partner onboarded | [ ] |
| 8 | Monitoring and ops in place | [ ] |

---

## URLs Reference

| Surface | Before Domain | After Domain |
|---------|--------------|--------------|
| Landing page | GitHub Pages URL | arbitercloud.com |
| Web app | arbiter-xyz.vercel.app | app.arbitercloud.com |
| Backend API | arbiter-api.fly.dev | api.arbitercloud.com |
| API docs | arbiter-api.fly.dev/docs | api.arbitercloud.com/docs |
| Admin panel | [web app]/admin | app.arbitercloud.com/admin |
