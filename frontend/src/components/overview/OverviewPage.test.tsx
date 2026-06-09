import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import OverviewPage from './OverviewPage'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderOverview() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <OverviewPage />
    </QueryClientProvider>
  )
}

describe('OverviewPage', () => {
  it('shows cost saved tile', async () => {
    renderOverview()
    expect(await screen.findByText(/cost saved/i)).toBeInTheDocument()
  })

  it('shows CO2e saved tile', async () => {
    renderOverview()
    expect(await screen.findByText(/co.?e saved/i)).toBeInTheDocument()
  })

  it('shows recs applied tile', async () => {
    renderOverview()
    expect(await screen.findByText(/recs applied/i)).toBeInTheDocument()
  })

  it('shows variance tile', async () => {
    renderOverview()
    const els = await screen.findAllByText(/variance/i)
    expect(els.length).toBeGreaterThan(0)
  })
})
