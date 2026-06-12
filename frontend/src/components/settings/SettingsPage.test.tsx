import { describe, it, expect } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import type { ExternalAccountLink, Subscription } from '@/types/api'
import SettingsPage from './SettingsPage'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <SettingsPage />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('SettingsPage', () => {
  it('renders the current mode from MSW (shadow)', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByText('Operational Mode')).toBeInTheDocument()
    })
    const shadowPills = screen.getAllByText('shadow')
    expect(shadowPills.length).toBeGreaterThan(0)
  })

  it('shows Promote button for shadow mode', async () => {
    renderPage()

    await waitFor(() =>
      expect(screen.getByRole('button', { name: /promote to advisory/i })).toBeInTheDocument()
    )
  })

  it('opens ModePromotionModal when Promote is clicked', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /promote to advisory/i }))
    await user.click(screen.getByRole('button', { name: /promote to advisory/i }))

    const dialog = screen.getByRole('dialog', { name: /promote to advisory/i })
    expect(dialog).toBeInTheDocument()
    expect(screen.getByText(/advisory mode/i)).toBeInTheDocument()
  })

  it('confirm button is disabled until reason is filled', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /promote to advisory/i }))
    await user.click(screen.getByRole('button', { name: /promote to advisory/i }))

    expect(screen.getByRole('button', { name: /confirm promotion/i })).toBeDisabled()
  })

  it('submits mode change and shows success banner', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /promote to advisory/i }))
    await user.click(screen.getByRole('button', { name: /promote to advisory/i }))

    await user.type(screen.getByLabelText(/reason/i), '30-day shadow trial complete.')
    await user.click(screen.getByRole('button', { name: /confirm promotion/i }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toBeInTheDocument()
      expect(screen.getByText(/mode changed to advisory/i)).toBeInTheDocument()
    })
  })

  it('renders API keys section with seed data', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByText('API Keys')).toBeInTheDocument()
      expect(screen.getByText('CI Pipeline')).toBeInTheDocument()
      expect(screen.getByText('Dev Laptop')).toBeInTheDocument()
    })
  })

  it('shows create key inline form when Create API Key is clicked', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /create api key/i }))
    await user.click(screen.getByRole('button', { name: /\+ create api key/i }))

    expect(screen.getByPlaceholderText(/key name/i)).toBeInTheDocument()
  })

  it('shows the one-time key value after creation', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /\+ create api key/i }))
    await user.click(screen.getByRole('button', { name: /\+ create api key/i }))

    await user.type(screen.getByPlaceholderText(/key name/i), 'My New Key')
    await user.click(screen.getByRole('button', { name: /^create$/i }))

    await waitFor(() => {
      expect(screen.getByText(/copy your new api key/i)).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /copy/i })).toBeInTheDocument()
    })
  })

  it('shows a Connect RunPod CTA when no account is linked', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByRole('link', { name: /connect runpod/i })).toHaveAttribute(
        'href',
        expect.stringContaining('/onboarding/connect-runpod')
      )
    })
  })

  it('shows connected RunPod status with sync and disconnect actions', async () => {
    const link: ExternalAccountLink = {
      id: 'link-001',
      provider: 'runpod',
      external_account_id: 'runpod-acct-1',
      status: 'connected',
      last_synced_at: '2026-06-10T12:00:00Z',
      last_sync_error: null,
      pod_count: 3,
    }
    server.use(http.get('/api/v1/integrations/runpod', () => HttpResponse.json(link)))

    const user = userEvent.setup()
    renderPage()

    await waitFor(() => {
      expect(screen.getByText(/3 pods/i)).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: /sync now/i })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /disconnect/i }))

    const dialog = await screen.findByRole('dialog')
    expect(dialog).toBeInTheDocument()

    await user.click(within(dialog).getByRole('button', { name: /^disconnect$/i }))

    await waitFor(() => {
      expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    })
  })

  it('does not show the Billing section for organization tenants', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByText(/connected · accounts/i)).toBeInTheDocument()
    })
    expect(screen.queryByText(/billing/i)).not.toBeInTheDocument()
  })

  it('shows an Upgrade to Pro button for individual free-plan tenants', async () => {
    server.use(
      http.get('/api/v1/tenants/me', () =>
        HttpResponse.json({
          id: 'tenant-uuid',
          name: 'jane@example.com',
          account_type: 'individual',
          plan: 'free',
          operational_mode: 'shadow',
          confidence_threshold: 0.5,
          settings: {},
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        })
      )
    )

    let checkoutCalled = false
    server.use(
      http.post('/api/v1/billing/checkout-session', () => {
        checkoutCalled = true
        return HttpResponse.json({ checkout_url: 'https://razorpay.example/checkout/sess-001' })
      })
    )

    const user = userEvent.setup()
    renderPage()

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /upgrade to pro/i })).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: /upgrade to pro/i }))

    await waitFor(() => {
      expect(checkoutCalled).toBe(true)
    })
  })

  it('shows a Cancel subscription flow for individual pro-plan tenants', async () => {
    server.use(
      http.get('/api/v1/tenants/me', () =>
        HttpResponse.json({
          id: 'tenant-uuid',
          name: 'jane@example.com',
          account_type: 'individual',
          plan: 'pro',
          operational_mode: 'shadow',
          confidence_threshold: 0.5,
          settings: {},
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
        })
      ),
      http.get('/api/v1/billing/subscription', () => {
        const subscription: Subscription = {
          plan: 'pro',
          status: 'active',
          current_period_end: '2026-07-01T00:00:00Z',
          razorpay_customer_id: 'cust-001',
        }
        return HttpResponse.json(subscription)
      })
    )

    const user = userEvent.setup()
    renderPage()

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /cancel subscription/i })).toBeInTheDocument()
    })

    await user.click(screen.getByRole('button', { name: /cancel subscription/i }))
    await user.click(screen.getByRole('button', { name: /confirm cancel/i }))

    await waitFor(() => {
      expect(screen.queryByRole('button', { name: /confirm cancel/i })).not.toBeInTheDocument()
    })
  })
})
