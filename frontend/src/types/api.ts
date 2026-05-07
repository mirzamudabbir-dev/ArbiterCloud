export type WorkloadClass =
  | 'latency_critical_inference'
  | 'background_inference'
  | 'training'
  | 'fine_tuning'
  | 'eval_experiment'

export type WorkloadStatus =
  | 'pending'
  | 'profiling'
  | 'optimizing'
  | 'recommendation_ready'
  | 'data_request'
  | 'executing'
  | 'completed'
  | 'failed'

export type OperationalMode = 'shadow' | 'advisory' | 'gated' | 'autonomous'

export interface TenantMode {
  mode: OperationalMode
  policy_class_overrides: unknown[]
}

export interface Workload {
  id: string
  class: WorkloadClass
  status: WorkloadStatus
  model: string
  hardware_id: string | null
  region: string
  data_location: string
  data_size_gb: number
  submitted_at: string
  tenant_id: string
}

export interface WorkloadProfile {
  energy_kwh: number
  co2e_kg: number
  cost_usd: number
  confidence: number
  source: 'telemetry' | 'model_estimate' | 'similarity_estimate' | 'fallback'
}

export interface RecommendationConfig {
  hardware_id: string
  region: string
  scheduled_at: string | null
  precision: string
}

export interface NaiveDefaultBaseline {
  hardware_id: string
  region: string
  estimated_cost_usd: number
  estimated_co2e_kg: number
}

export interface CounterfactualAlternative {
  rank: number
  config: RecommendationConfig
  predicted_co2e_kg: number
  predicted_cost_usd: number
  confidence: number
}

export interface Recommendation {
  type: 'recommendation'
  id: string
  rank: number
  config: RecommendationConfig
  predicted_co2e_kg: number
  predicted_cost_usd: number
  predicted_egress_cost_usd: number
  predicted_latency_ms: number
  confidence: number
  explanation: string
  naive_default_baseline: NaiveDefaultBaseline
  counterfactual_alternatives: CounterfactualAlternative[]
}

export interface DataRequest {
  type: 'data_request'
  id: string
  reason: string
  suggested_action: string
  blocking_recommendation: boolean
}

export type RecommendationOrDataRequest = Recommendation | DataRequest

export interface PaginatedWorkloads {
  items: Workload[]
  total: number
  page: number
  page_size: number
}

export interface VarianceByClass {
  workload_class: WorkloadClass
  variance_p50: number
  variance_p90: number
  sample_count: number
}

export interface VarianceByModel {
  model: string
  variance_p50: number
  variance_p90: number
  sample_count: number
}

export interface VarianceHistogramBucket {
  bucket_start: number
  bucket_end: number
  count: number
}
