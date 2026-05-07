import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { http, HttpResponse } from 'msw'
import { handlers } from '@/test/handlers'
import RecommendationsPage from './RecommendationsPage'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <RecommendationsPage />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('RecommendationsPage', () => {
  it('shows the shadow mode banner when mode is shadow', async () => {
    renderPage()
    // Default handler returns mode: 'shadow'
    expect(await screen.findByText(/shadow mode/i)).toBeInTheDocument()
  })

  it('shows recommendation_ready workloads in the inbox', async () => {
    renderPage()
    // wl-001 and wl-003 are recommendation_ready in the seed data
    expect(await screen.findByText('wl-001')).toBeInTheDocument()
    expect(await screen.findByText('wl-003')).toBeInTheDocument()
  })

  it('Apply button is disabled with accessible label in shadow mode', async () => {
    renderPage()
    const applyButtons = await screen.findAllByRole('button', { name: /apply/i })
    for (const btn of applyButtons) {
      expect(btn).toBeDisabled()
    }
  })

  it('Apply button tooltip explains shadow mode restriction', async () => {
    renderPage()
    const wrappers = await screen.findAllByRole('group', { name: /apply disabled/i })
    expect(wrappers.length).toBeGreaterThan(0)
    expect(wrappers[0]).toHaveAttribute('title', expect.stringMatching(/shadow mode/i))
  })

  it('Apply button is enabled in advisory mode', async () => {
    server.use(
      http.get('/api/v1/tenants/me/mode', () =>
        HttpResponse.json({ mode: 'advisory', policy_class_overrides: [] })
      )
    )
    renderPage()
    const applyButtons = await screen.findAllByRole('button', { name: /apply/i })
    for (const btn of applyButtons) {
      expect(btn).not.toBeDisabled()
    }
  })
})
