import { http, HttpResponse } from 'msw'
import type {
  PaginatedWorkloads,
  Workload,
  WorkloadProfile,
  Recommendation,
  DataRequest,
  VarianceByClass,
  VarianceByModel,
  VarianceHistogramBucket,
} from '@/types/api'

const SEED_WORKLOADS: Workload[] = [
  {
    id: 'wl-001',
    class: 'training',
    status: 'recommendation_ready',
    model: 'llama-3-70b',
    hardware_id: 'a100-80gb',
    region: 'us-east-1',
    data_location: 's3://tenant-data/training',
    data_size_gb: 120,
    submitted_at: '2026-05-01T10:00:00Z',
    tenant_id: 'tenant-uuid',
  },
  {
    id: 'wl-002',
    class: 'background_inference',
    status: 'data_request',
    model: 'mistral-7b',
    hardware_id: null,
    region: 'eu-west-1',
    data_location: 's3://tenant-data/inference',
    data_size_gb: 5,
    submitted_at: '2026-05-02T14:30:00Z',
    tenant_id: 'tenant-uuid',
  },
  {
    id: 'wl-003',
    class: 'eval_experiment',
    status: 'recommendation_ready',
    model: 'gpt-j-6b',
    hardware_id: 'a10g',
    region: 'us-west-2',
    data_location: 's3://tenant-data/eval',
    data_size_gb: 2,
    submitted_at: '2026-05-03T09:15:00Z',
    tenant_id: 'tenant-uuid',
  },
  {
    id: 'wl-004',
    class: 'fine_tuning',
    status: 'completed',
    model: 'llama-3-8b',
    hardware_id: 'a100-40gb',
    region: 'us-east-1',
    data_location: 's3://tenant-data/finetune',
    data_size_gb: 18,
    submitted_at: '2026-05-04T11:00:00Z',
    tenant_id: 'tenant-uuid',
  },
  {
    id: 'wl-005',
    class: 'latency_critical_inference',
    status: 'optimizing',
    model: 'whisper-large-v3',
    hardware_id: 'l4',
    region: 'eu-central-1',
    data_location: 's3://tenant-data/serving',
    data_size_gb: 1,
    submitted_at: '2026-05-05T08:00:00Z',
    tenant_id: 'tenant-uuid',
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
    hardware_id: 'v100-32gb',
    region: 'us-east-1',
    estimated_cost_usd: 31.2,
    estimated_co2e_kg: 18.3,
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
  { workload_class: 'training', variance_p50: 0.08, variance_p90: 0.19, sample_count: 142 },
  { workload_class: 'background_inference', variance_p50: 0.05, variance_p90: 0.13, sample_count: 891 },
  { workload_class: 'fine_tuning', variance_p50: 0.11, variance_p90: 0.24, sample_count: 34 },
  { workload_class: 'eval_experiment', variance_p50: 0.03, variance_p90: 0.09, sample_count: 207 },
  { workload_class: 'latency_critical_inference', variance_p50: 0.06, variance_p90: 0.14, sample_count: 1203 },
]

const SEED_VARIANCE_BY_MODEL: VarianceByModel[] = [
  { model: 'llama-3-70b', variance_p50: 0.07, variance_p90: 0.17, sample_count: 89 },
  { model: 'mistral-7b', variance_p50: 0.04, variance_p90: 0.11, sample_count: 412 },
  { model: 'gpt-j-6b', variance_p50: 0.09, variance_p90: 0.22, sample_count: 56 },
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

  http.get('/api/v1/reports/summary', () =>
    HttpResponse.json({
      total_cost_saved_usd: 1234.56,
      total_co2e_saved_kg: 89.3,
      recommendations_applied_this_week: 12,
    })
  ),

  http.get('/api/v1/validation/summary', () =>
    HttpResponse.json({ variance_p50: 0.08, variance_p90: 0.19, period_days: 30 })
  ),

  http.get('/api/v1/workloads', ({ request }) => {
    const url = new URL(request.url)
    const classFilter = url.searchParams.get('class')
    const statusFilter = url.searchParams.get('status')
    const search = url.searchParams.get('search')?.toLowerCase() ?? ''
    const page = Number(url.searchParams.get('page') ?? 1)
    const pageSize = Number(url.searchParams.get('page_size') ?? 20)

    let items = [...SEED_WORKLOADS]

    if (classFilter) items = items.filter((w) => w.class === classFilter)
    if (statusFilter) items = items.filter((w) => w.status === statusFilter)
    if (search) items = items.filter((w) => w.model.toLowerCase().includes(search) || w.id.includes(search))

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
]
