import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { http, HttpResponse } from 'msw'
import { handlers } from '@/test/handlers'
import RoutingDecisionPanel from './RoutingDecisionPanel'
import type { RoutingDecision, RoutingTier } from '@/types/api'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function makeDecision(tier: RoutingTier, scoreValue: number): RoutingDecision {
  return {
    recommended_model_id: 'llama-3-8b',
    tier,
    score: { value: scoreValue, signals: {}, method: 'intent_scorer_v1' },
    rationale: `${tier} tier selected`,
    alternatives: [{ model_id: 'mistral-7b', cost_weight: 0.6 }],
  }
}

function renderPanel(overrides?: Parameters<typeof server.use>[0][]) {
  if (overrides) server.use(...overrides)
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <RoutingDecisionPanel workloadId="wl-001" workloadStatus="recommendation_ready" />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('RoutingDecisionPanel', () => {
  it('renders simple tier badge with correct label', async () => {
    server.use(
      http.post('/api/v1/workloads/:id/route', () =>
        HttpResponse.json(makeDecision('simple', 0.2))
      )
    )
    renderPanel()
    expect(await screen.findByText('Simple')).toBeInTheDocument()
  })

  it('renders moderate tier badge with correct label', async () => {
    server.use(
      http.post('/api/v1/workloads/:id/route', () =>
        HttpResponse.json(makeDecision('moderate', 0.55))
      )
    )
    renderPanel()
    expect(await screen.findByText('Moderate')).toBeInTheDocument()
  })

  it('renders complex tier badge with correct label', async () => {
    server.use(
      http.post('/api/v1/workloads/:id/route', () =>
        HttpResponse.json(makeDecision('complex', 0.85))
      )
    )
    renderPanel()
    expect(await screen.findByText('Complex')).toBeInTheDocument()
  })

  it('Re-route button is disabled in shadow mode', async () => {
    // global handlers already return mode: 'shadow' — no override needed
    server.use(
      http.post('/api/v1/workloads/:id/route', () =>
        HttpResponse.json(makeDecision('moderate', 0.5))
      )
    )
    renderPanel()
    // wait for routing data to load so the button is rendered
    await screen.findByText('Moderate')
    const button = screen.getByRole('button', { name: /re-route/i })
    expect(button).toBeDisabled()
  })

  it('Re-route button is enabled in advisory mode', async () => {
    server.use(
      http.get('/api/v1/tenants/me/mode', () =>
        HttpResponse.json({ mode: 'advisory', policy_class_overrides: [] })
      ),
      http.post('/api/v1/workloads/:id/route', () =>
        HttpResponse.json(makeDecision('simple', 0.2))
      )
    )
    renderPanel()
    await screen.findByText('Simple')
    const button = screen.getByRole('button', { name: /re-route/i })
    expect(button).not.toBeDisabled()
  })
})
