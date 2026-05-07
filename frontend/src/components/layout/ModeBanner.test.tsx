import { render, screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import ModeBanner from './ModeBanner'

const server = setupServer(
  http.get('/api/v1/tenants/me/mode', () => HttpResponse.json({ mode: 'shadow', policy_class_overrides: [] }))
)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderBanner(mode = 'shadow') {
  server.use(
    http.get('/api/v1/tenants/me/mode', () => HttpResponse.json({ mode, policy_class_overrides: [] }))
  )
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <ModeBanner />
    </QueryClientProvider>
  )
}

describe('ModeBanner', () => {
  it('renders with data-testid mode-banner', async () => {
    renderBanner()
    expect(await screen.findByTestId('mode-banner')).toBeInTheDocument()
  })

  it('shows shadow mode text', async () => {
    renderBanner('shadow')
    expect(await screen.findByText(/shadow/i)).toBeInTheDocument()
  })

  it('shows autonomous mode text', async () => {
    renderBanner('autonomous')
    expect(await screen.findByText(/autonomous/i)).toBeInTheDocument()
  })
})
