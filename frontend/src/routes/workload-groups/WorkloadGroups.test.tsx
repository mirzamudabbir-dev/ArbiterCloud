import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { setupServer } from 'msw/node'
import { http, HttpResponse } from 'msw'
import { handlers } from '@/test/handlers'
import WorkloadGroupsPage from './index'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function Wrapper({ children }: { children: React.ReactNode }) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter>{children}</MemoryRouter>
    </QueryClientProvider>
  )
}

describe('WorkloadGroupsPage', () => {
  it('renders a row for each group returned by the API', async () => {
    render(<WorkloadGroupsPage />, { wrapper: Wrapper })
    expect(await screen.findByText('llama-70b data-parallel run')).toBeInTheDocument()
    expect(screen.getByText('mistral pipeline run')).toBeInTheDocument()
  })

  it('shows sharding strategy badge', async () => {
    render(<WorkloadGroupsPage />, { wrapper: Wrapper })
    expect(await screen.findByText('data-parallel')).toBeInTheDocument()
    expect(screen.getByText('pipeline-parallel')).toBeInTheDocument()
  })

  it('shows shard count', async () => {
    render(<WorkloadGroupsPage />, { wrapper: Wrapper })
    const table = await screen.findByRole('table', { name: /workload groups/i })
    expect(within(table).getByText('2')).toBeInTheDocument()
    expect(within(table).getByText('4')).toBeInTheDocument()
  })

  it('shows confidence pill for groups with a score', async () => {
    render(<WorkloadGroupsPage />, { wrapper: Wrapper })
    // group_confidence 0.85 → "85%"
    expect(await screen.findByText('85%')).toBeInTheDocument()
  })

  it('shows group name as a link to the detail page', async () => {
    render(<WorkloadGroupsPage />, { wrapper: Wrapper })
    const link = await screen.findByRole('link', { name: 'llama-70b data-parallel run' })
    expect(link).toHaveAttribute('href', '/workload-groups/grp-001')
  })

  it('shows empty state when no groups exist', async () => {
    server.use(
      http.get('/api/v1/workload-groups', () => HttpResponse.json([]))
    )
    render(<WorkloadGroupsPage />, { wrapper: Wrapper })
    expect(await screen.findByText(/no workload groups submitted yet/i)).toBeInTheDocument()
  })

  it('shows error state when API fails', async () => {
    server.use(
      http.get('/api/v1/workload-groups', () => HttpResponse.json({}, { status: 500 }))
    )
    render(<WorkloadGroupsPage />, { wrapper: Wrapper })
    expect(await screen.findByRole('alert')).toHaveTextContent(/failed to load/i)
  })
})
