import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import WorkloadDetailPage from './WorkloadDetailPage'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderDetail(id: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/workloads/${id}`]}>
        <Routes>
          <Route path="/workloads/:id" element={<WorkloadDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('WorkloadDetailPage', () => {
  it('renders the submitted configuration section', async () => {
    renderDetail('wl-001')
    expect(await screen.findByRole('region', { name: /submitted configuration/i })).toBeInTheDocument()
    expect(await screen.findByRole('heading', { name: 'llama-3-70b training run' })).toBeInTheDocument()
  })

  it('renders the profile section with confidence and source', async () => {
    renderDetail('wl-001')
    expect(await screen.findByRole('region', { name: /profile/i })).toBeInTheDocument()
    // wl-001 has model_estimate source
    expect(await screen.findByText(/model estimate/i)).toBeInTheDocument()
  })

  it('renders a recommendation panel for wl-001 (odd ID → recommendation)', async () => {
    renderDetail('wl-001')
    // wl-001 ends in '1' (odd) → Recommendation
    expect(await screen.findByRole('region', { name: /optimizer output/i })).toBeInTheDocument()
    expect(await screen.findByText(/recommended configuration/i)).toBeInTheDocument()
  })

  it('renders a DataRequest panel for wl-002 (even ID → data_request)', async () => {
    renderDetail('wl-002')
    // wl-002 ends in '2' (even) → DataRequest
    expect(await screen.findByRole('region', { name: /optimizer output/i })).toBeInTheDocument()
    expect(await screen.findByText(/data request/i)).toBeInTheDocument()
  })

  it('shows a breadcrumb link back to workloads', async () => {
    renderDetail('wl-001')
    expect(await screen.findByRole('link', { name: /workloads/i })).toHaveAttribute('href', '/workloads')
  })
})
