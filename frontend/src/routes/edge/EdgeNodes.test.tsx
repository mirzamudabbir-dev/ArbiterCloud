import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { http, HttpResponse } from 'msw'
import { handlers } from '@/test/handlers'
import EdgeNodesPage from './index'
import EdgeNodeDetailPage from './EdgeNodeDetail'
import RoutingDecisionPanel from '@/routes/workloads/RoutingDecisionPanel'
import type { EdgeNode, RecommendationConfig } from '@/types/api'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function makeQC() {
  return new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
}

function renderList(overrides?: Parameters<typeof server.use>[0][]) {
  if (overrides) server.use(...overrides)
  return render(
    <QueryClientProvider client={makeQC()}>
      <MemoryRouter>
        <EdgeNodesPage />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('EdgeNodesPage', () => {
  it('renders online status badge with correct style', async () => {
    renderList()
    const badge = await screen.findByText('Online')
    expect(badge).toBeInTheDocument()
    expect(badge.className).toMatch(/green/)
  })

  it('renders degraded status badge with correct style', async () => {
    renderList()
    const badge = await screen.findByText('Degraded')
    expect(badge).toBeInTheDocument()
    expect(badge.className).toMatch(/yellow/)
  })

  it('renders offline status badge with correct style', async () => {
    renderList()
    const badge = await screen.findByText('Offline')
    expect(badge).toBeInTheDocument()
    expect(badge.className).toMatch(/red/)
  })

  it('renders empty state when node list is empty', async () => {
    server.use(
      http.get('/api/v1/edge/nodes', () => HttpResponse.json([]))
    )
    renderList()
    expect(await screen.findByText(/No edge nodes registered/)).toBeInTheDocument()
  })
})

describe('EdgeNodeDetail', () => {
  function renderDetail(nodeId = 'node-001', overrides?: Parameters<typeof server.use>[0][]) {
    if (overrides) server.use(...overrides)
    return render(
      <QueryClientProvider client={makeQC()}>
        <MemoryRouter initialEntries={[`/edge/${nodeId}`]}>
          <Routes>
            <Route path="/edge/:id" element={<EdgeNodeDetailPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>
    )
  }

  it('renders capacity gauges from latest heartbeat', async () => {
    renderDetail()
    expect(await screen.findByText('Available capacity')).toBeInTheDocument()
    expect(screen.getByText('Current load')).toBeInTheDocument()
  })

  it('renders metric tiles from heartbeat metrics', async () => {
    renderDetail()
    expect(await screen.findByText('power draw w')).toBeInTheDocument()
  })

  it('renders not found on missing node', async () => {
    server.use(
      http.get('/api/v1/edge/nodes/:node_id', () =>
        HttpResponse.json({ detail: 'not found' }, { status: 404 })
      )
    )
    renderDetail('missing-node')
    expect(await screen.findByText(/Edge node not found/)).toBeInTheDocument()
  })
})

describe('RoutingDecisionPanel — Edge badge', () => {
  function renderPanel(config?: RecommendationConfig, edgeNodeOverride?: EdgeNode) {
    if (edgeNodeOverride) {
      server.use(
        http.get('/api/v1/edge/nodes/:node_id', () => HttpResponse.json(edgeNodeOverride))
      )
    }
    server.use(
      http.post('/api/v1/workloads/:id/route', () =>
        HttpResponse.json({
          recommended_model_id: 'llama-3-8b',
          tier: 'simple',
          score: 0.2,
          rationale: 'simple',
          alternatives: [],
        })
      )
    )
    return render(
      <QueryClientProvider client={makeQC()}>
        <MemoryRouter>
          <RoutingDecisionPanel
            workloadId="wl-001"
            workloadStatus="recommendation_ready"
            recommendationConfig={config}
          />
        </MemoryRouter>
      </QueryClientProvider>
    )
  }

  it('does not render Edge badge when node_type is cloud', async () => {
    const cloudConfig: RecommendationConfig = {
      hardware_id: 'a100-80gb',
      region: 'us-east-1',
      scheduled_at: null,
      precision: 'bf16',
      node_type: 'cloud',
    }
    renderPanel(cloudConfig)
    await screen.findByText('Simple')
    expect(screen.queryByText(/Edge/)).not.toBeInTheDocument()
  })

  it('renders Edge badge when node_type is edge', async () => {
    const edgeConfig: RecommendationConfig = {
      hardware_id: 'a100-80gb',
      region: 'us-east-1',
      scheduled_at: null,
      precision: 'bf16',
      node_type: 'edge',
      edge_node_id: 'node-001',
    }
    const node: EdgeNode = {
      id: 'node-001',
      tenant_id: 'tenant-uuid',
      name: 'edge-us-east-1a',
      location: 'New York DC',
      region_code: 'us-east-1',
      status: 'online',
      hardware_profile: [],
      last_heartbeat_at: new Date().toISOString(),
      registered_at: '2026-04-01T10:00:00Z',
    }
    renderPanel(edgeConfig, node)
    await screen.findByText('Simple')
    expect(await screen.findByText(/Edge: edge-us-east-1a/)).toBeInTheDocument()
  })
})
