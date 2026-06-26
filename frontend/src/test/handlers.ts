import { http, HttpResponse } from 'msw'
import type {
  PaginatedWorkloads,
  Workload,
  WorkloadGroup,
  WorkloadGroupDetail,
  GroupRecommendation,
  GroupDataRequest,
  WorkloadProfile,
  Recommendation,
  DataRequest,
  VarianceByClass,
  VarianceByModel,
  VarianceHistogramBucket,
  Policy,
  DryRunResult,
  ReportSummary,
  ExportJob,
  ApiKey,
  ApiKeyCreated,
  TenantMode,
  RoutingDecision,
  BusinessMetric,
  CostAttribution,
  AttributionTrendPoint,
  EdgeNode,
  EdgeNodeDetail,
  EdgeWorkloadAssignment,
  ExternalAccountLink,
  Subscription,
  CheckoutSessionResponse,
  CancelSubscriptionResponse,
} from '@/types/api'

const SEED_WORKLOADS: Workload[] = [
  {
    id: 'wl-001',
    tenant_id: 'tenant-uuid',
    name: 'llama-3-70b training run',
    workload_class: 'training',
    model_id: 'model-uuid-001',
    framework: 'pytorch',
    status: 'recommendation_ready',
    submitted_config: { region: 'us-east-1' },
    sla: {},
    allowed_regions: ['us-east-1'],
    data_location: 's3://tenant-data/training',
    data_size_gb: 120,
    meta: {},
    group_id: null,
    shard_index: null,
    created_at: '2026-05-01T10:00:00Z',
    updated_at: '2026-05-01T10:00:00Z',
  },
  {
    id: 'wl-002',
    tenant_id: 'tenant-uuid',
    name: 'mistral-7b inference',
    workload_class: 'background_inference',
    model_id: 'model-uuid-002',
    framework: 'vllm',
    status: 'data_requested',
    submitted_config: { region: 'eu-west-1' },
    sla: {},
    allowed_regions: ['eu-west-1'],
    data_location: 's3://tenant-data/inference',
    data_size_gb: 5,
    meta: {},
    group_id: null,
    shard_index: null,
    created_at: '2026-05-02T14:30:00Z',
    updated_at: '2026-05-02T14:30:00Z',
  },
  {
    id: 'wl-003',
    tenant_id: 'tenant-uuid',
    name: 'gpt-j-6b eval',
    workload_class: 'eval_experiment',
    model_id: 'model-uuid-003',
    framework: 'pytorch',
    status: 'recommendation_ready',
    submitted_config: { region: 'us-west-2' },
    sla: {},
    allowed_regions: ['us-west-2'],
    data_location: 's3://tenant-data/eval',
    data_size_gb: 2,
    meta: {},
    group_id: null,
    shard_index: null,
    created_at: '2026-05-03T09:15:00Z',
    updated_at: '2026-05-03T09:15:00Z',
  },
  {
    id: 'wl-004',
    tenant_id: 'tenant-uuid',
    name: 'llama-3-8b fine-tune',
    workload_class: 'fine_tuning',
    model_id: 'model-uuid-004',
    framework: 'pytorch',
    status: 'completed',
    submitted_config: { region: 'us-east-1' },
    sla: {},
    allowed_regions: ['us-east-1'],
    data_location: 's3://tenant-data/finetune',
    data_size_gb: 18,
    meta: {},
    group_id: null,
    shard_index: null,
    created_at: '2026-05-04T11:00:00Z',
    updated_at: '2026-05-04T11:00:00Z',
  },
  {
    id: 'wl-005',
    tenant_id: 'tenant-uuid',
    name: 'whisper-large-v3 serving',
    workload_class: 'latency_critical_inference',
    model_id: 'model-uuid-005',
    framework: 'triton',
    status: 'ready',
    submitted_config: { region: 'eu-central-1' },
    sla: {},
    allowed_regions: ['eu-central-1'],
    data_location: 's3://tenant-data/serving',
    data_size_gb: 1,
    meta: {},
    group_id: null,
    shard_index: null,
    created_at: '2026-05-05T08:00:00Z',
    updated_at: '2026-05-05T08:00:00Z',
  },
]

const SEED_PROFILE: WorkloadProfile = {
  energy_kwh: 42.5,
  co2e_kg: 18.3,
  cost_usd: 31.2,
  confidence: 0.82,
  source: 'model_estimate',
}

const SEED_RECOMMENDATION: Recommendation = {
  type: 'recommendation',
  id: 'rec-001',
  rank: 1,
  config: {
    hardware_id: 'a100-80gb',
    region: 'us-east-1',
    scheduled_at: null,
    precision: 'bf16',
  },
  predicted_co2e_kg: 12.6,
  predicted_cost_usd: 21.4,
  predicted_egress_cost_usd: 0.8,
  predicted_latency_ms: 14400000,
  confidence: 0.82,
  explanation:
    'A100-80GB in us-east-1 saves 31% cost vs naive default by matching bf16 precision and co-locating with training data.',
  naive_default_baseline: {
    config: { hardware_id: 'v100-32gb', region: 'us-east-1', precision: 'bf16' },
    predicted_cost_usd: 31.2,
    predicted_co2e_kg: 18.3,
  },
  counterfactual_alternatives: [
    {
      rank: 2,
      config: { hardware_id: 'h100-80gb', region: 'us-east-1', scheduled_at: null, precision: 'bf16' },
      predicted_co2e_kg: 10.1,
      predicted_cost_usd: 38.7,
      confidence: 0.79,
    },
    {
      rank: 3,
      config: { hardware_id: 'a100-40gb', region: 'us-west-2', scheduled_at: null, precision: 'fp16' },
      predicted_co2e_kg: 14.2,
      predicted_cost_usd: 24.0,
      confidence: 0.74,
    },
  ],
}

const SEED_DATA_REQUEST: DataRequest = {
  type: 'data_request',
  id: 'dr-002',
  reason: 'no_catalog_match',
  suggested_action: 'run_calibration',
  blocking_recommendation: true,
}

const SEED_VARIANCE_BY_CLASS: VarianceByClass[] = [
  { workload_class: 'training',                    metrics: { mean_co2e: 0.08, mean_cost: 0.06, mean_latency: 0.04, record_count: 142 } },
  { workload_class: 'background_inference',        metrics: { mean_co2e: 0.05, mean_cost: 0.03, mean_latency: 0.02, record_count: 891 } },
  { workload_class: 'fine_tuning',                 metrics: { mean_co2e: 0.11, mean_cost: 0.09, mean_latency: 0.07, record_count: 34 } },
  { workload_class: 'eval_experiment',             metrics: { mean_co2e: 0.03, mean_cost: 0.02, mean_latency: 0.01, record_count: 207 } },
  { workload_class: 'latency_critical_inference',  metrics: { mean_co2e: 0.06, mean_cost: 0.05, mean_latency: 0.03, record_count: 1203 } },
]

const SEED_VARIANCE_BY_MODEL: VarianceByModel[] = [
  { model_id: 'llama-3-70b', metrics: { mean_co2e: 0.07, mean_cost: 0.05, mean_latency: 0.03, record_count: 89 } },
  { model_id: 'mistral-7b',  metrics: { mean_co2e: 0.04, mean_cost: 0.03, mean_latency: 0.02, record_count: 412 } },
  { model_id: 'gpt-j-6b',   metrics: { mean_co2e: 0.09, mean_cost: 0.07, mean_latency: 0.05, record_count: 56 } },
]

const SEED_POLICIES: Policy[] = [
  {
    id: 'pol-001',
    name: 'max-carbon-per-request',
    scope: 'inference',
    yaml_content:
      '- name: max_carbon_per_request\n  scope: inference\n  hard_limit:\n    metric: gco2e_per_request\n    operator: "<="\n    value: 80\n',
    created_at: '2026-04-20T10:00:00Z',
    updated_at: '2026-04-20T10:00:00Z',
    tenant_id: 'tenant-uuid',
  },
  {
    id: 'pol-002',
    name: 'prefer-renewables',
    scope: 'training',
    yaml_content:
      '- name: prefer_renewables\n  soft_preference:\n    weight: 0.3\n    expression: "grid_intensity < 200"\n',
    created_at: '2026-04-22T14:00:00Z',
    updated_at: '2026-04-22T14:00:00Z',
    tenant_id: 'tenant-uuid',
  },
]

const SEED_DRY_RUN: DryRunResult = {
  matched_workloads: 14,
  blocked_workloads: 3,
  modified_workloads: 6,
  sample_results: [
    { workload_id: 'wl-001', action: 'modified', reason: 'Grid intensity 210 > 200; region reranked.' },
    { workload_id: 'wl-002', action: 'blocked', reason: 'gco2e_per_request 95 > hard limit 80.' },
    { workload_id: 'wl-003', action: 'allowed', reason: 'All constraints satisfied.' },
  ],
}

const SEED_REPORT_SUMMARY: ReportSummary = {
  period_from: '2026-04-07T00:00:00Z',
  period_to: '2026-05-07T00:00:00Z',
  total_workloads: 47,
  recommendations_issued: 12,
  data_requests_issued: 3,
  total_cost_savings_usd: 1234.56,
  total_carbon_savings_kg: 89.3,
  avg_variance_cost: 0.08,
  avg_variance_carbon: 0.11,
  sla_compliance_pct: 0.97,
}

let exportCallCount = 0
const SEED_EXPORT_JOB_PENDING: ExportJob = {
  id: 'exp-001',
  status: 'pending',
  format: 'csv',
  download_url: null,
}
const SEED_EXPORT_JOB_DONE: ExportJob = {
  id: 'exp-001',
  status: 'completed',
  format: 'csv',
  download_url: '/api/v1/reports/exports/exp-001/download',
}

const SEED_API_KEYS: ApiKey[] = [
  {
    id: 'key-001',
    name: 'CI Pipeline',
    prefix: 'ck_live_abc',
    created_at: '2026-03-01T09:00:00Z',
    last_used_at: '2026-05-06T12:00:00Z',
  },
  {
    id: 'key-002',
    name: 'Dev Laptop',
    prefix: 'ck_live_def',
    created_at: '2026-04-10T11:00:00Z',
    last_used_at: null,
  },
]

// 10-bucket distribution centred near 0. Endpoint not yet in §7 — tracked for backend addition.
const SEED_HISTOGRAM_BUCKETS: VarianceHistogramBucket[] = [
  { bucket_start: -0.5, bucket_end: -0.4, count: 2 },
  { bucket_start: -0.4, bucket_end: -0.3, count: 5 },
  { bucket_start: -0.3, bucket_end: -0.2, count: 14 },
  { bucket_start: -0.2, bucket_end: -0.1, count: 38 },
  { bucket_start: -0.1, bucket_end: 0.0, count: 124 },
  { bucket_start: 0.0, bucket_end: 0.1, count: 318 },
  { bucket_start: 0.1, bucket_end: 0.2, count: 187 },
  { bucket_start: 0.2, bucket_end: 0.3, count: 64 },
  { bucket_start: 0.3, bucket_end: 0.4, count: 21 },
  { bucket_start: 0.4, bucket_end: 0.5, count: 7 },
]

export const handlers = [
  http.post('/api/v1/auth/login', () =>
    HttpResponse.json({
      access_token: 'test-access-token',
      refresh_token: 'test-refresh-token',
      user_id: 'user-uuid',
      tenant_id: 'tenant-uuid',
      role: 'admin',
    })
  ),

  http.post('/api/v1/auth/register', () =>
    HttpResponse.json(
      {
        access_token: 'test-access-token',
        refresh_token: 'test-refresh-token',
        user_id: 'user-uuid',
        tenant_id: 'tenant-uuid',
        role: 'admin',
      },
      { status: 201 }
    )
  ),

  http.get('/api/v1/tenants/me/mode', () =>
    HttpResponse.json({ mode: 'shadow', policy_class_overrides: [] })
  ),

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
  ),

  http.get('/api/v1/reports/summary', () =>
    HttpResponse.json(SEED_REPORT_SUMMARY)
  ),

  http.get('/api/v1/validation/summary', () =>
    HttpResponse.json({
      sustained_variance: 0.09,
      variance_7d:  { mean_co2e: 0.07, mean_cost: 0.05, mean_latency: 0.04, record_count: 12 },
      variance_30d: { mean_co2e: 0.08, mean_cost: 0.06, mean_latency: 0.05, record_count: 47 },
      variance_90d: { mean_co2e: 0.09, mean_cost: 0.07, mean_latency: 0.06, record_count: 140 },
    })
  ),

  http.get('/api/v1/workloads', ({ request }) => {
    const url = new URL(request.url)
    const classFilter = url.searchParams.get('class')
    const statusFilter = url.searchParams.get('status')
    const search = url.searchParams.get('search')?.toLowerCase() ?? ''
    const page = Number(url.searchParams.get('page') ?? 1)
    const pageSize = Number(url.searchParams.get('page_size') ?? 20)

    let items = [...SEED_WORKLOADS]

    if (classFilter) items = items.filter((w) => w.workload_class === classFilter)
    if (statusFilter) items = items.filter((w) => w.status === statusFilter)
    if (search) items = items.filter((w) => w.name.toLowerCase().includes(search) || w.id.includes(search))

    const total = items.length
    const start = (page - 1) * pageSize
    const paged = items.slice(start, start + pageSize)

    const response: PaginatedWorkloads = { items: paged, total, page, page_size: pageSize }
    return HttpResponse.json(response)
  }),

  http.get('/api/v1/workloads/:id', ({ params }) => {
    const workload = SEED_WORKLOADS.find((w) => w.id === params['id'])
    if (!workload) return HttpResponse.json({ status: 404 }, { status: 404 })
    return HttpResponse.json(workload)
  }),

  http.get('/api/v1/workloads/:id/profile', ({ params }) => {
    const workload = SEED_WORKLOADS.find((w) => w.id === params['id'])
    if (!workload) return HttpResponse.json({ status: 404 }, { status: 404 })
    return HttpResponse.json(SEED_PROFILE)
  }),

  // Alternates recommendation vs data_request based on the last digit of the ID being odd/even.
  http.get('/api/v1/workloads/:id/recommendation', ({ params }) => {
    const id = String(params['id'])
    const lastChar = id.at(-1) ?? '0'
    const isEven = Number.isNaN(parseInt(lastChar)) ? false : parseInt(lastChar) % 2 === 0
    return HttpResponse.json(isEven ? SEED_DATA_REQUEST : SEED_RECOMMENDATION)
  }),

  http.post('/api/v1/workloads/:id/route', () => {
    const decision: RoutingDecision = {
      recommended_model_id: 'llama-3-8b',
      tier: 'moderate',
      score: { value: 0.52, signals: { complexity: 0.6, cost_sensitivity: 0.4 }, method: 'intent_scorer_v1' },
      rationale: 'Moderate complexity — mid-tier model balances cost and capability.',
      alternatives: [
        { model_id: 'llama-3-70b', cost_weight: 1.8 },
        { model_id: 'mistral-7b', cost_weight: 0.6 },
      ],
    }
    return HttpResponse.json(decision)
  }),

  http.post('/api/v1/workloads/:id/execute', () =>
    HttpResponse.json({ status: 'executing' })
  ),

  http.get('/api/v1/validation/by-class', () =>
    HttpResponse.json(SEED_VARIANCE_BY_CLASS)
  ),

  http.get('/api/v1/validation/by-model', () =>
    HttpResponse.json(SEED_VARIANCE_BY_MODEL)
  ),

  http.get('/api/v1/validation/histogram', () =>
    HttpResponse.json(SEED_HISTOGRAM_BUCKETS)
  ),

  // Policies
  http.get('/api/v1/policies', () => HttpResponse.json(SEED_POLICIES)),

  http.post('/api/v1/policies', async ({ request }) => {
    const body = (await request.json()) as Partial<Policy>
    const created: Policy = {
      id: `pol-${Date.now()}`,
      name: body.name ?? '',
      scope: body.scope ?? 'all',
      yaml_content: body.yaml_content ?? '',
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
      tenant_id: 'tenant-uuid',
    }
    return HttpResponse.json(created, { status: 201 })
  }),

  http.put('/api/v1/policies/:id', async ({ params, request }) => {
    const body = (await request.json()) as Partial<Policy>
    const updated: Policy = {
      id: String(params['id']),
      name: body.name ?? '',
      scope: body.scope ?? 'all',
      yaml_content: body.yaml_content ?? '',
      created_at: '2026-04-20T10:00:00Z',
      updated_at: new Date().toISOString(),
      tenant_id: 'tenant-uuid',
    }
    return HttpResponse.json(updated)
  }),

  http.delete('/api/v1/policies/:id', () => new HttpResponse(null, { status: 204 })),

  http.post('/api/v1/policies/:id/dry-run', () => HttpResponse.json(SEED_DRY_RUN)),

  // Reports
  http.post('/api/v1/reports/export', () =>
    HttpResponse.json({ id: 'exp-001', status: 'pending', format: 'csv', download_url: null }, { status: 202 })
  ),

  http.get('/api/v1/reports/exports/:id', () => {
    exportCallCount++
    return HttpResponse.json(exportCallCount >= 2 ? SEED_EXPORT_JOB_DONE : SEED_EXPORT_JOB_PENDING)
  }),

  // API keys
  http.get('/api/v1/auth/api-keys', () => HttpResponse.json(SEED_API_KEYS)),

  http.post('/api/v1/auth/api-keys', async ({ request }) => {
    const body = (await request.json()) as { name: string }
    const created: ApiKeyCreated = {
      id: `key-${Date.now()}`,
      name: body.name,
      prefix: 'ck_live_new',
      key: 'ck_live_new_supersecretkey1234567890',
      created_at: new Date().toISOString(),
      last_used_at: null,
    }
    return HttpResponse.json(created, { status: 201 })
  }),

  http.delete('/api/v1/auth/api-keys/:id', () => new HttpResponse(null, { status: 204 })),

  // Mode promotion
  http.post('/api/v1/tenants/me/mode', async ({ request }) => {
    const body = (await request.json()) as { to_mode: string; reason: string }
    const result: TenantMode = { operational_mode: body.to_mode as TenantMode['operational_mode'], tenant_id: 'test-tenant-id' }
    return HttpResponse.json(result)
  }),

  // Unit economics
  http.get('/api/v1/unit-economics/metrics', () => {
    const metrics: BusinessMetric[] = [
      { id: 'metric-001', tenant_id: 'tenant-uuid', name: 'successful_interaction', unit: 'interaction', description: 'Successful customer interaction' },
      { id: 'metric-002', tenant_id: 'tenant-uuid', name: 'document_processed', unit: 'document', description: 'Document processed successfully' },
    ]
    return HttpResponse.json(metrics)
  }),

  http.post('/api/v1/unit-economics/metrics', async ({ request }) => {
    const body = (await request.json()) as Partial<BusinessMetric>
    const created: BusinessMetric = {
      id: `metric-${Date.now()}`,
      tenant_id: 'tenant-uuid',
      name: body.name ?? '',
      unit: body.unit ?? '',
      description: body.description ?? '',
    }
    return HttpResponse.json(created, { status: 201 })
  }),

  http.get('/api/v1/unit-economics/attribution', ({ request }) => {
    const url = new URL(request.url)
    const metricId = url.searchParams.get('metric_id')
    if (!metricId) return HttpResponse.json([])
    const rows: CostAttribution[] = [
      {
        id: 'attr-001',
        tenant_id: 'tenant-uuid',
        metric_id: metricId,
        period_start: '2026-05-01T00:00:00Z',
        period_end: '2026-05-01T23:59:59Z',
        total_cost_usd: 12.5,
        total_co2e_kg: 0.34,
        total_outcome_value: 500,
        cost_per_unit: 0.025,
        co2e_per_unit: 0.00068,
        workload_count: 5,
        computed_at: '2026-05-02T01:00:00Z',
      },
    ]
    return HttpResponse.json(rows)
  }),

  http.get('/api/v1/unit-economics/attribution/trend', ({ request }) => {
    const url = new URL(request.url)
    const metricId = url.searchParams.get('metric_id')
    if (!metricId) return HttpResponse.json([])
    const trend: AttributionTrendPoint[] = [
      { week: '2026-W17', cost_per_unit: 0.028, co2e_per_unit: 0.00072 },
      { week: '2026-W18', cost_per_unit: 0.025, co2e_per_unit: 0.00068 },
      { week: '2026-W19', cost_per_unit: 0.022, co2e_per_unit: 0.00061 },
    ]
    return HttpResponse.json(trend)
  }),

  // Edge nodes
  http.get('/api/v1/edge/nodes', () => {
    const nodes: EdgeNode[] = [
      {
        id: 'node-001',
        tenant_id: 'tenant-uuid',
        name: 'edge-us-east-1a',
        location: 'New York DC',
        region_code: 'us-east-1',
        status: 'online',
        hardware_profile: [],
        last_heartbeat_at: new Date(Date.now() - 12_000).toISOString(),
        registered_at: '2026-04-01T10:00:00Z',
      },
      {
        id: 'node-002',
        tenant_id: 'tenant-uuid',
        name: 'edge-eu-west-1a',
        location: 'Dublin DC',
        region_code: 'eu-west-1',
        status: 'degraded',
        hardware_profile: [],
        last_heartbeat_at: new Date(Date.now() - 90_000).toISOString(),
        registered_at: '2026-04-05T08:00:00Z',
      },
      {
        id: 'node-003',
        tenant_id: 'tenant-uuid',
        name: 'edge-ap-south-1a',
        location: 'Mumbai DC',
        region_code: 'ap-south-1',
        status: 'offline',
        hardware_profile: [],
        last_heartbeat_at: new Date(Date.now() - 3_600_000).toISOString(),
        registered_at: '2026-04-10T06:00:00Z',
      },
    ]
    return HttpResponse.json(nodes)
  }),

  http.get('/api/v1/edge/nodes/:node_id', ({ params }) => {
    const detail: EdgeNodeDetail = {
      id: String(params['node_id']),
      tenant_id: 'tenant-uuid',
      name: 'edge-us-east-1a',
      location: 'New York DC',
      region_code: 'us-east-1',
      status: 'online',
      hardware_profile: [],
      last_heartbeat_at: new Date(Date.now() - 12_000).toISOString(),
      registered_at: '2026-04-01T10:00:00Z',
      recent_heartbeats: [
        {
          id: 'hb-001',
          node_id: String(params['node_id']),
          received_at: new Date(Date.now() - 12_000).toISOString(),
          available_capacity_pct: 72,
          current_load_pct: 28,
          active_workload_ids: ['wl-001'],
          metrics: { power_draw_w: 320, memory_used_gb: 18.4, temp_c: 62 },
        },
      ],
    }
    return HttpResponse.json(detail)
  }),

  http.post('/api/v1/integrations/runpod/connect', () => {
    const link: ExternalAccountLink = {
      id: 'link-001',
      provider: 'runpod',
      external_account_id: 'runpod-acct-1',
      status: 'connected',
      last_synced_at: null,
      last_sync_error: null,
      pod_count: 0,
    }
    return HttpResponse.json(link, { status: 201 })
  }),

  http.get('/api/v1/integrations/runpod', () =>
    HttpResponse.json(
      { type: 'about:blank', title: 'Not Found', status: 404, detail: 'No RunPod account linked', code: 'not_found' },
      { status: 404 }
    )
  ),

  http.post('/api/v1/integrations/runpod/sync', () => new HttpResponse(null, { status: 202 })),

  http.delete('/api/v1/integrations/runpod', () => new HttpResponse(null, { status: 204 })),

  http.get('/api/v1/billing/subscription', () => {
    const subscription: Subscription = {
      plan: 'free',
      status: null,
      current_period_end: null,
      razorpay_customer_id: null,
    }
    return HttpResponse.json(subscription)
  }),

  http.post('/api/v1/billing/checkout-session', () => {
    const response: CheckoutSessionResponse = { checkout_url: 'https://razorpay.example/checkout/sess-001' }
    return HttpResponse.json(response)
  }),

  http.post('/api/v1/billing/cancel-subscription', () => {
    const response: CancelSubscriptionResponse = { status: 'canceled' }
    return HttpResponse.json(response)
  }),

  http.get('/api/v1/edge/assignments', () => {
    const assignments: EdgeWorkloadAssignment[] = [
      {
        id: 'asgn-001',
        tenant_id: 'tenant-uuid',
        workload_id: 'wl-001',
        node_id: 'node-001',
        assigned_at: new Date(Date.now() - 600_000).toISOString(),
        status: 'running',
        result_reported_at: null,
      },
    ]
    return HttpResponse.json(assignments)
  }),

  // Workload groups
  http.get('/api/v1/workload-groups', () => {
    const groups: WorkloadGroup[] = [
      {
        id: 'grp-001',
        tenant_id: 'tenant-uuid',
        name: 'llama-70b data-parallel run',
        sharding_strategy: 'data_parallel',
        shard_count: 2,
        co_location_required: true,
        shared_sla: { max_cost_usd: 200 },
        status: 'recommended',
        group_confidence: 0.85,
        created_at: '2026-06-01T10:00:00Z',
        updated_at: '2026-06-01T10:05:00Z',
      },
      {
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
    ]
    return HttpResponse.json(groups)
  }),

  http.get('/api/v1/workload-groups/:id', ({ params }) => {
    const shards: Workload[] = [
      {
        id: 'shard-001',
        tenant_id: 'tenant-uuid',
        name: 'llama-70b data-parallel run-shard-0',
        workload_class: 'training',
        model_id: 'model-uuid-001',
        framework: 'pytorch',
        status: 'recommendation_ready',
        submitted_config: { region: 'us-east-1', estimated_duration_hours: 4 },
        sla: {},
        allowed_regions: ['us-east-1'],
        data_location: 'us-east-1',
        data_size_gb: 80,
        meta: {},
        group_id: String(params['id']),
        shard_index: 0,
        created_at: '2026-06-01T10:00:00Z',
        updated_at: '2026-06-01T10:01:00Z',
      },
      {
        id: 'shard-002',
        tenant_id: 'tenant-uuid',
        name: 'llama-70b data-parallel run-shard-1',
        workload_class: 'training',
        model_id: 'model-uuid-001',
        framework: 'pytorch',
        status: 'recommendation_ready',
        submitted_config: { region: 'us-east-1', estimated_duration_hours: 4 },
        sla: {},
        allowed_regions: ['us-east-1'],
        data_location: 'us-east-1',
        data_size_gb: 80,
        meta: {},
        group_id: String(params['id']),
        shard_index: 1,
        created_at: '2026-06-01T10:00:00Z',
        updated_at: '2026-06-01T10:01:00Z',
      },
    ]
    const detail: WorkloadGroupDetail = {
      group: {
        id: String(params['id']),
        tenant_id: 'tenant-uuid',
        name: 'llama-70b data-parallel run',
        sharding_strategy: 'data_parallel',
        shard_count: 2,
        co_location_required: true,
        shared_sla: { max_cost_usd: 200 },
        status: 'recommended',
        group_confidence: 0.85,
        created_at: '2026-06-01T10:00:00Z',
        updated_at: '2026-06-01T10:05:00Z',
      },
      shards,
    }
    return HttpResponse.json(detail)
  }),

  http.get('/api/v1/workload-groups/:id/recommendation', () => {
    const rec: GroupRecommendation = {
      type: 'group_recommendation',
      id: 'grec-001',
      tenant_id: 'tenant-uuid',
      group_id: 'grp-001',
      config: { hardware_id: 'a100-80gb', hardware_model: 'NVIDIA A100 80GB', region: 'us-east-1' },
      per_shard_configs: null,
      predicted_total_cost_usd: 142.50,
      predicted_total_co2e_kg: 28.40,
      predicted_total_egress_cost_usd: 0.00,
      confidence: 0.85,
      explanation: '2 shards co-located on NVIDIA A100 80GB in us-east-1.',
      naive_default_baseline: { total_cost_usd: 180.00, total_co2e_kg: 36.00, shard_count: 2 },
      counterfactual_alternatives: {
        alternatives: [
          {
            rank: 2,
            hardware_model: 'NVIDIA H100 80GB',
            region: 'eu-west-1',
            predicted_total_cost_usd: 165.00,
            predicted_total_co2e_kg: 20.00,
            predicted_total_egress_cost_usd: 14.40,
            confidence: 0.81,
          },
        ],
      },
      generated_at: '2026-06-01T10:05:00Z',
      created_at: '2026-06-01T10:05:00Z',
      updated_at: '2026-06-01T10:05:00Z',
    }
    return HttpResponse.json(rec)
  }),

  http.get('/api/v1/workload-groups/grp-dr/recommendation', () => {
    const dr: GroupDataRequest = {
      type: 'group_data_request',
      id: 'gdr-001',
      tenant_id: 'tenant-uuid',
      group_id: 'grp-dr',
      reason: 'low_confidence',
      suggested_action: 'run_calibration',
      blocking_shard_index: 1,
      details: { confidence: 0.3, threshold: 0.5 },
      created_at: '2026-06-01T10:02:00Z',
      updated_at: '2026-06-01T10:02:00Z',
    }
    return HttpResponse.json(dr)
  }),
]
