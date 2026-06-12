import { test, expect, type Page } from '@playwright/test'
import type { ExternalAccountLink, PaginatedWorkloads } from '../src/types/api'

interface TokenResponse {
  access_token: string
  refresh_token: string
  user_id: string
  tenant_id: string
  role: string
}

async function mockSignupAndAppShell(page: Page) {
  const tokens: TokenResponse = {
    access_token: 'e2e-test-token',
    refresh_token: 'e2e-test-refresh',
    user_id: 'user-uuid',
    tenant_id: 'tenant-uuid',
    role: 'admin',
  }

  await page.route('/api/v1/auth/register', (route) =>
    route.fulfill({ json: tokens, status: 201 })
  )

  await page.route('/api/v1/tenants/me/mode', (route) =>
    route.fulfill({ json: { mode: 'shadow', policy_class_overrides: [] } })
  )

  await page.route('/api/v1/tenants/me', (route) =>
    route.fulfill({
      json: {
        id: 'tenant-uuid',
        name: 'jane@example.com',
        account_type: 'individual',
        plan: 'free',
        operational_mode: 'shadow',
        confidence_threshold: 0.5,
        settings: {},
        created_at: '2026-01-01T00:00:00Z',
        updated_at: '2026-01-01T00:00:00Z',
      },
    })
  )

  await page.route('/api/v1/workloads**', (route) => {
    const empty: PaginatedWorkloads = { items: [], total: 0, page: 1, page_size: 20 }
    return route.fulfill({ json: empty })
  })
}

async function fillIndividualSignup(page: Page) {
  await page.goto('/signup')
  await page.getByRole('radio', { name: /individual/i }).check()
  await page.getByLabel('Email').fill(`e2e+${Date.now()}@example.com`)
  await page.getByLabel('Password').fill('password12345')
  await page.getByRole('button', { name: /create account/i }).click()
}

test.describe('individual signup onboarding', () => {
  test('signup as individual → connect RunPod → redirected to /workloads', async ({ page }) => {
    await mockSignupAndAppShell(page)

    await page.route('/api/v1/integrations/runpod/connect', (route) => {
      const link: ExternalAccountLink = {
        id: 'link-001',
        provider: 'runpod',
        external_account_id: 'runpod-acct-1',
        status: 'connected',
        last_synced_at: null,
        last_sync_error: null,
        pod_count: 0,
      }
      return route.fulfill({ json: link, status: 201 })
    })

    await fillIndividualSignup(page)

    await expect(page).toHaveURL('/onboarding/connect-runpod')

    await page.getByLabel(/runpod api key/i).fill('rp-e2e-test-key')
    await page.getByRole('button', { name: /connect runpod/i }).click()

    await expect(page).toHaveURL('/workloads')
  })

  test('signup as individual → "Skip for now" → redirected to /workloads', async ({ page }) => {
    await mockSignupAndAppShell(page)

    await fillIndividualSignup(page)

    await expect(page).toHaveURL('/onboarding/connect-runpod')

    await page.getByRole('button', { name: /skip for now/i }).click()

    await expect(page).toHaveURL('/workloads')
  })
})
