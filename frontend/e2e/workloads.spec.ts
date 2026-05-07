import { test, expect, type Page } from '@playwright/test'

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
  await page.route('/api/v1/tenants/me/mode', (route) =>
    route.fulfill({ json: { mode: 'shadow', policy_class_overrides: [] } })
  )
  await page.route('/api/v1/reports/summary**', (route) =>
    route.fulfill({
      json: {
        total_cost_saved_usd: 1234.56,
        total_co2e_saved_kg: 89.3,
        recommendations_applied_this_week: 12,
      },
    })
  )
  await page.route('/api/v1/validation/summary**', (route) =>
    route.fulfill({ json: { variance_p50: 0.08, variance_p90: 0.19, period_days: 30 } })
  )
}

test.describe('workloads happy path', () => {
  test('load workloads list, open detail, see recommendation panel', async ({ page }) => {
    await injectAuth(page)
    await mockCoreApis(page)

    await page.route('/api/v1/workloads**', (route) => {
      const url = new URL(route.request().url())
      const id = url.pathname.split('/')[4]

      // Detail page: GET /workloads/:id
      if (id && id !== '' && !url.pathname.endsWith('/recommendation') && !url.pathname.endsWith('/profile')) {
        return route.fulfill({
          json: {
            id,
            class: 'training',
            status: 'recommendation_ready',
            model: 'llama-3-70b',
            hardware_id: 'a100-80gb',
            region: 'us-east-1',
            data_location: 's3://tenant-data/training',
            data_size_gb: 120,
            submitted_at: '2026-05-01T10:00:00Z',
            tenant_id: 'tenant-uuid',
          },
        })
      }

      // List page
      return route.fulfill({
        json: {
          items: [
            {
              id: 'wl-e2e-1',
              class: 'training',
              status: 'recommendation_ready',
              model: 'llama-3-70b',
              hardware_id: 'a100-80gb',
              region: 'us-east-1',
              data_location: 's3://tenant-data/training',
              data_size_gb: 120,
              submitted_at: '2026-05-01T10:00:00Z',
              tenant_id: 'tenant-uuid',
            },
          ],
          total: 1,
          page: 1,
          page_size: 20,
        },
      })
    })

    await page.route('/api/v1/workloads/*/profile', (route) =>
      route.fulfill({
        json: {
          energy_kwh: 42.5,
          co2e_kg: 18.3,
          cost_usd: 31.2,
          confidence: 0.82,
          source: 'model_estimate',
        },
      })
    )

    await page.route('/api/v1/workloads/*/recommendation', (route) =>
      route.fulfill({
        json: {
          type: 'recommendation',
          id: 'rec-e2e-1',
          rank: 1,
          config: {
            hardware_id: 'a100-80gb',
            region: 'us-east-1',
            scheduled_at: null,
            precision: 'bf16',
          },
          predicted_co2e_kg: 12.6,
          predicted_cost_usd: 21.4,
          predicted_egress_cost_usd: 0.8,
          predicted_latency_ms: 14400000,
          confidence: 0.82,
          explanation: 'A100-80GB in us-east-1 saves 31% cost vs naive default.',
          naive_default_baseline: {
            hardware_id: 'v100-32gb',
            region: 'us-east-1',
            estimated_cost_usd: 31.2,
            estimated_co2e_kg: 18.3,
          },
          counterfactual_alternatives: [],
        },
      })
    )

    await page.goto('/workloads')

    // List renders
    await expect(page.getByText('wl-e2e-1')).toBeVisible()
    await expect(page.getByText('llama-3-70b')).toBeVisible()

    // Click row to open detail
    await page.getByRole('link', { name: /view workload wl-e2e-1/i }).click()
    await expect(page).toHaveURL(/\/workloads\/wl-e2e-1/)

    // Detail sections visible
    await expect(page.getByRole('region', { name: /submitted configuration/i })).toBeVisible()
    await expect(page.getByRole('region', { name: /profile/i })).toBeVisible()
    await expect(page.getByRole('region', { name: /optimizer output/i })).toBeVisible()

    // Recommendation panel content
    await expect(page.getByText(/recommended configuration/i)).toBeVisible()
    await expect(page.getByText('A100-80GB in us-east-1 saves 31% cost vs naive default.')).toBeVisible()
  })
})

test.describe('validation page', () => {
  test('renders histogram, by-class table, by-model table, and methodology link', async ({ page }) => {
    await injectAuth(page)
    await mockCoreApis(page)

    await page.route('/api/v1/validation/histogram**', (route) =>
      route.fulfill({
        json: [
          { bucket_start: -0.1, bucket_end: 0.0, count: 124 },
          { bucket_start: 0.0, bucket_end: 0.1, count: 318 },
          { bucket_start: 0.1, bucket_end: 0.2, count: 187 },
        ],
      })
    )

    await page.route('/api/v1/validation/by-class**', (route) =>
      route.fulfill({
        json: [
          { workload_class: 'training', variance_p50: 0.08, variance_p90: 0.19, sample_count: 142 },
          { workload_class: 'background_inference', variance_p50: 0.05, variance_p90: 0.13, sample_count: 891 },
        ],
      })
    )

    await page.route('/api/v1/validation/by-model**', (route) =>
      route.fulfill({
        json: [
          { model: 'llama-3-70b', variance_p50: 0.07, variance_p90: 0.17, sample_count: 89 },
          { model: 'mistral-7b', variance_p50: 0.04, variance_p90: 0.11, sample_count: 412 },
        ],
      })
    )

    await page.goto('/validation')

    await expect(page.getByText(/30-day prediction accuracy/i)).toBeVisible()
    await expect(page.getByRole('link', { name: /methodology/i })).toBeVisible()

    // By-class table
    const classTable = page.getByRole('table', { name: /variance by workload class/i })
    await expect(classTable).toBeVisible()
    await expect(classTable.getByText('training')).toBeVisible()

    // By-model table
    const modelTable = page.getByRole('table', { name: /variance by model/i })
    await expect(modelTable).toBeVisible()
    await expect(modelTable.getByText('llama-3-70b')).toBeVisible()
    await expect(modelTable.getByText('mistral-7b')).toBeVisible()
  })
})
