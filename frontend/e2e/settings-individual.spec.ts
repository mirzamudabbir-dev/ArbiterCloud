import { test, expect, type Page } from '@playwright/test'
import type { ExternalAccountLink, Subscription } from '../src/types/api'

async function injectAuth(page: Page) {
  await page.addInitScript(() => {
    localStorage.setItem('access_token', 'e2e-test-token')
    localStorage.setItem('refresh_token', 'e2e-test-refresh')
    localStorage.setItem('user_id', 'user-uuid')
    localStorage.setItem('tenant_id', 'tenant-uuid')
    localStorage.setItem('role', 'admin')
  })
}

async function mockIndividualTenant(page: Page) {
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

  await page.route('/api/v1/auth/api-keys', (route) => route.fulfill({ json: [] }))

  await page.route('/api/v1/billing/subscription', (route) => {
    const subscription: Subscription = {
      plan: 'free',
      status: null,
      current_period_end: null,
      razorpay_customer_id: null,
    }
    return route.fulfill({ json: subscription })
  })
}

test.describe('individual tenant settings', () => {
  test('hides Policies from nav and shows Connected Accounts + Billing sections', async ({ page }) => {
    await injectAuth(page)
    await mockIndividualTenant(page)

    await page.route('/api/v1/integrations/runpod', (route) =>
      route.fulfill({
        json: { type: 'about:blank', title: 'Not Found', status: 404, detail: 'No RunPod account linked', code: 'not_found' },
        status: 404,
      })
    )

    await page.goto('/settings')

    // /policies is absent from the nav for individual tenants
    await expect(page.getByRole('navigation').getByRole('link', { name: /policies/i })).not.toBeVisible()
    await expect(page.getByRole('navigation').getByRole('link', { name: /workloads/i })).toBeVisible()

    // Connected accounts: not connected → CTA
    await expect(page.getByRole('link', { name: /connect runpod/i })).toBeVisible()

    // Billing section visible with Upgrade to Pro for free plan
    await expect(page.getByRole('button', { name: /upgrade to pro/i })).toBeVisible()
  })

  test('shows connected RunPod status and the disconnect confirmation modal', async ({ page }) => {
    await injectAuth(page)
    await mockIndividualTenant(page)

    let connected = true

    await page.route('/api/v1/integrations/runpod', (route) => {
      if (route.request().method() === 'DELETE') {
        connected = false
        return route.fulfill({ status: 204 })
      }
      if (!connected) {
        return route.fulfill({
          json: { type: 'about:blank', title: 'Not Found', status: 404, detail: 'No RunPod account linked', code: 'not_found' },
          status: 404,
        })
      }
      const link: ExternalAccountLink = {
        id: 'link-001',
        provider: 'runpod',
        external_account_id: 'runpod-acct-1',
        status: 'connected',
        last_synced_at: '2026-06-10T12:00:00Z',
        last_sync_error: null,
        pod_count: 2,
      }
      return route.fulfill({ json: link })
    })

    await page.goto('/settings')

    await expect(page.getByText(/2 pods/i)).toBeVisible()

    await page.getByRole('button', { name: /disconnect/i }).click()

    const modal = page.getByRole('dialog')
    await expect(modal).toBeVisible()

    await modal.getByRole('button', { name: /^disconnect$/i }).click()

    await expect(modal).not.toBeVisible()
    await expect(page.getByRole('link', { name: /connect runpod/i })).toBeVisible()
  })
})
