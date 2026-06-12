import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import Sidebar from './Sidebar'

const server = setupServer(
  http.get('/api/v1/tenants/me', () =>
    HttpResponse.json({
      id: 'tenant-uuid',
      name: 'Acme Corp',
      account_type: 'organization',
      plan: 'free',
      operational_mode: 'shadow',
      confidence_threshold: 0.5,
      settings: {},
      created_at: '2026-01-01T00:00:00Z',
      updated_at: '2026-01-01T00:00:00Z',
    })
  )
)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderSidebar() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <Sidebar />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('Sidebar', () => {
  it('shows the Policies nav item for organization tenants', async () => {
    renderSidebar()

    await waitFor(() => {
      expect(screen.getByRole('link', { name: /policies/i })).toBeInTheDocument()
    })
  })

  it('hides the Policies nav item for individual tenants', async () => {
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

    renderSidebar()

    await waitFor(() => {
      expect(screen.getByRole('link', { name: /workloads/i })).toBeInTheDocument()
      expect(screen.queryByRole('link', { name: /policies/i })).not.toBeInTheDocument()
    })
  })
})
