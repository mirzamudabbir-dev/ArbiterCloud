import { test, expect, type Page } from '@playwright/test'
import type { Policy, TenantMode } from '../src/types/api'

async function injectAuth(page: Page) {
  await page.addInitScript(() => {
    localStorage.setItem('access_token', 'e2e-test-token')
    localStorage.setItem('refresh_token', 'e2e-test-refresh')
    localStorage.setItem('user_id', 'user-uuid')
    localStorage.setItem('tenant_id', 'tenant-uuid')
    localStorage.setItem('role', 'admin')
  })
}

async function mockCoreApis(page: Page) {
  await page.route('/api/v1/reports/summary**', (route) =>
    route.fulfill({
      json: {
        total_cost_saved_usd: 1234.56,
        total_co2e_saved_kg: 89.3,
        recommendations_applied: 12,
        workloads_processed: 47,
      },
    })
  )
  await page.route('/api/v1/validation/summary**', (route) =>
    route.fulfill({ json: { variance_p50: 0.08, variance_p90: 0.19, period_days: 30 } })
  )
}

test.describe('policies flow', () => {
  test('create a policy, run dry-run, see counts', async ({ page }) => {
    await injectAuth(page)
    await mockCoreApis(page)

    const policies: Policy[] = []

    await page.route('/api/v1/tenants/me/mode', (route) =>
      route.fulfill({ json: { mode: 'advisory', policy_class_overrides: [] } })
    )

    await page.route('/api/v1/policies**', async (route) => {
      const method = route.request().method()
      const url = route.request().url()

      if (url.includes('/dry-run') && method === 'POST') {
        return route.fulfill({
          json: {
            matched_workloads: 5,
            blocked_workloads: 1,
            modified_workloads: 2,
            sample_results: [
              { workload_id: 'wl-e2e-1', action: 'blocked', reason: 'Carbon limit exceeded.' },
            ],
          },
        })
      }

      if (method === 'GET') {
        return route.fulfill({ json: policies })
      }

      if (method === 'POST') {
        let body: { name?: string; scope?: string; yaml_content?: string } = {}
        try {
          body = JSON.parse(route.request().postData() ?? '{}') as typeof body
        } catch {
          // ignore
        }
        const created: Policy = {
          id: 'pol-e2e-1',
          name: body.name ?? 'unnamed',
          scope: body.scope ?? 'all',
          yaml_content: body.yaml_content ?? '',
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
          tenant_id: 'tenant-uuid',
        }
        policies.push(created)
        return route.fulfill({ json: created, status: 201 })
      }
    })

    await page.goto('/policies')

    // Empty state first
    await expect(page.getByRole('button', { name: /\+ new policy/i })).toBeVisible()

    // Open create modal
    await page.getByRole('button', { name: /\+ new policy/i }).click()
    await expect(page.getByRole('dialog', { name: /new policy/i })).toBeVisible()

    // Fill name
    await page.getByLabel(/name/i).fill('e2e-test-policy')

    // Fill scope
    await page.getByLabel(/scope/i).selectOption('inference')

    // Type in CodeMirror editor
    const editor = page.locator('.cm-content')
    await editor.click()
    await page.keyboard.type('- name: e2e_policy\n  scope: inference')

    // Save
    await page.getByRole('button', { name: /save policy/i }).click()

    // Policy appears in table
    await expect(page.getByText('e2e-test-policy')).toBeVisible()

    // Click Dry Run
    await page.getByRole('button', { name: /dry run/i }).first().click()

    // See results panel with counts
    const panel = page.getByRole('region', { name: /dry-run results/i })
    await expect(panel).toBeVisible()
    await expect(panel.getByText('5', { exact: true })).toBeVisible()
    await expect(panel.getByText('1', { exact: true }).first()).toBeVisible()
    await expect(panel.getByText('2', { exact: true })).toBeVisible()
  })
})

test.describe('settings mode promotion', () => {
  test('promote mode, see confirmation modal, confirm, see success banner', async ({ page }) => {
    await injectAuth(page)
    await mockCoreApis(page)

    let currentMode: TenantMode['mode'] = 'shadow'

    await page.route('/api/v1/tenants/me/mode', async (route) => {
      if (route.request().method() === 'GET') {
        return route.fulfill({ json: { mode: currentMode, policy_class_overrides: [] } })
      }
      // POST — promote
      let body: { mode?: string } = {}
      try {
        body = JSON.parse(route.request().postData() ?? '{}') as typeof body
      } catch {
        // ignore
      }
      currentMode = (body.mode ?? currentMode) as TenantMode['mode']
      return route.fulfill({ json: { mode: currentMode, policy_class_overrides: [] } })
    })

    await page.route('/api/v1/auth/api-keys', (route) =>
      route.fulfill({ json: [] })
    )

    await page.goto('/settings')

    // Current mode badge visible
    await expect(page.getByText('shadow').first()).toBeVisible()

    // Promote button
    await expect(page.getByRole('button', { name: /promote to advisory/i })).toBeVisible()
    await page.getByRole('button', { name: /promote to advisory/i }).click()

    // Confirmation modal
    const modal = page.getByRole('dialog', { name: /promote to advisory/i })
    await expect(modal).toBeVisible()

    // Modal contains §3 advisory description text
    await expect(modal.getByText(/surfaces recommendations/i)).toBeVisible()

    // Confirm button disabled until reason filled
    await expect(modal.getByRole('button', { name: /confirm promotion/i })).toBeDisabled()

    // Fill reason
    await modal.getByLabel(/reason/i).fill('Shadow trial complete — variance <10% for 30 days.')

    // Confirm
    await modal.getByRole('button', { name: /confirm promotion/i }).click()

    // Modal dismisses
    await expect(modal).not.toBeVisible()

    // Success banner
    await expect(page.getByRole('status')).toBeVisible()
    await expect(page.getByText(/mode changed to advisory/i)).toBeVisible()
  })
})
