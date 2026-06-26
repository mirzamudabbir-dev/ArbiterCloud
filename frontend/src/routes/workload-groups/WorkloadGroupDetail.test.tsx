import { render, screen, within } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { setupServer } from 'msw/node'
import { http, HttpResponse } from 'msw'
import { handlers } from '@/test/handlers'
import type { GroupDataRequest } from '@/types/api'
import WorkloadGroupDetailPage from './[id]'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function Wrapper({ id }: { id: string }) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/workload-groups/${id}`]}>
        <Routes>
          <Route path="/workload-groups/:id" element={<WorkloadGroupDetailPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('WorkloadGroupDetailPage', () => {
  it('renders the group name and strategy', async () => {
    render(<Wrapper id="grp-001" />)
    expect(await screen.findByText('llama-70b data-parallel run')).toBeInTheDocument()
    expect(screen.getByText('data-parallel')).toBeInTheDocument()
  })

  it('renders the shards table with shard indices', async () => {
    render(<Wrapper id="grp-001" />)
    const table = await screen.findByRole('table', { name: /group shards/i })
    const cells = table.querySelectorAll('td')
    const cellTexts = Array.from(cells).map((c) => c.textContent?.trim())
    expect(cellTexts).toContain('0')
    expect(cellTexts).toContain('1')
  })

  it('renders the recommendation panel for recommended groups', async () => {
    render(<Wrapper id="grp-001" />)
    const panelHeader = await screen.findByText(/joint recommendation/i)
    const panel = panelHeader.closest('div') as HTMLElement
    expect(within(panel).getByText('NVIDIA A100 80GB')).toBeInTheDocument()
    // region appears in both shards table and rec panel — check inside the panel
    expect(within(panel).getAllByText('us-east-1').length).toBeGreaterThan(0)
  })

  it('shows predicted savings vs naive baseline', async () => {
    render(<Wrapper id="grp-001" />)
    // cost saved = 180.00 - 142.50 = 37.50
    expect(await screen.findByText('$37.50')).toBeInTheDocument()
  })

  it('renders a DataRequest panel when the API returns a data_request', async () => {
    const dr: GroupDataRequest = {
      type: 'group_data_request',
      id: 'gdr-001',
      tenant_id: 'tenant-uuid',
      group_id: 'grp-dr',
      reason: 'low_confidence',
      suggested_action: 'run_calibration',
      blocking_shard_index: 1,
      details: {},
      created_at: '2026-06-01T10:02:00Z',
      updated_at: '2026-06-01T10:02:00Z',
    }
    server.use(
      http.get('/api/v1/workload-groups/grp-dr', () =>
        HttpResponse.json({
          group: {
            id: 'grp-dr',
            tenant_id: 'tenant-uuid',
            name: 'blocked group',
            sharding_strategy: 'data_parallel',
            shard_count: 2,
            co_location_required: true,
            shared_sla: {},
            status: 'data_requested',
            group_confidence: null,
            created_at: '2026-06-01T10:00:00Z',
            updated_at: '2026-06-01T10:02:00Z',
          },
          shards: [],
        })
      ),
      http.get('/api/v1/workload-groups/grp-dr/recommendation', () =>
        HttpResponse.json(dr)
      )
    )
    render(<Wrapper id="grp-dr" />)
    // Wait for the recommendation panel to render, not just the status badge
    expect(
      await screen.findByText(/shard 1 is below the confidence threshold/i)
    ).toBeInTheDocument()
    expect(await screen.findByText(/run calibration/i)).toBeInTheDocument()
  })

  it('shows pending state message for collecting groups', async () => {
    server.use(
      http.get('/api/v1/workload-groups/grp-002', () =>
        HttpResponse.json({
          group: {
            id: 'grp-002',
            tenant_id: 'tenant-uuid',
            name: 'mistral pipeline run',
            sharding_strategy: 'pipeline_parallel',
            shard_count: 4,
            co_location_required: true,
            shared_sla: {},
            status: 'collecting',
            group_confidence: null,
            created_at: '2026-06-02T09:00:00Z',
            updated_at: '2026-06-02T09:00:00Z',
          },
          shards: [],
        })
      )
    )
    render(<Wrapper id="grp-002" />)
    expect(await screen.findByText(/waiting for all shards/i)).toBeInTheDocument()
  })

  it('shows error state when group fetch fails', async () => {
    server.use(
      http.get('/api/v1/workload-groups/bad-id', () =>
        HttpResponse.json({}, { status: 404 })
      )
    )
    render(<Wrapper id="bad-id" />)
    expect(await screen.findByRole('alert')).toHaveTextContent(/failed to load/i)
  })
})
