export type WorkloadClass =
  | 'latency_critical_inference'
  | 'background_inference'
  | 'training'
  | 'fine_tuning'
  | 'eval_experiment'

export type WorkloadStatus =
  | 'pending'
  | 'analyzing'
  | 'ready'
  | 'recommendation_ready'
  | 'data_requested'
  | 'running'
  | 'completed'
  | 'failed'

export type OperationalMode = 'shadow' | 'advisory' | 'gated' | 'autonomous'

export type AccountType = 'organization' | 'individual'

export type TenantPlan = 'free' | 'pro' | 'enterprise'

export interface TenantMode {
  operational_mode: OperationalMode
  tenant_id: string
}

export interface Tenant {
  id: string
  name: string
  account_type: AccountType
  plan: TenantPlan
  operational_mode: OperationalMode
  confidence_threshold: number
  settings: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface Workload {
  id: string
  tenant_id: string
  name: string
  workload_class: WorkloadClass
  model_id: string
  framework: string
  status: WorkloadStatus
  submitted_config: Record<string, unknown>
  sla: Record<string, unknown>
  data_location: string
  data_size_gb: number
  allowed_regions: string[]
  meta: Record<string, unknown>
  group_id: string | null
  shard_index: number | null
  created_at: string
  updated_at: string
}

export interface WorkloadProfile {
  energy_kwh: number
  co2e_kg: number
  cost_usd: number
  confidence: number
  source:
    | 'telemetry'
    | 'model_estimate'
    | 'similarity_estimate'
    | 'fallback'
    | 'calibration'
    | 'hardware_equivalence'
}

export interface RecommendationConfig {
  hardware_id: string
  region: string
  scheduled_at: string | null
  precision: string
  node_type?: 'cloud' | 'edge'
  edge_node_id?: string | null
  profile_source?: string
}

export interface NaiveDefaultBaseline {
  config: {
    hardware_id: string
    region: string
    precision?: string
    estimated_duration_hours?: number
  }
  predicted_cost_usd: number
  predicted_co2e_kg: number
  predicted_egress_cost_usd?: number
  predicted_energy_kwh?: number
  confidence?: number
  source?: string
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

export type RoutingTier = 'simple' | 'moderate' | 'complex'

export interface RoutingAlternative {
  model_id: string
  cost_weight: number
}

export interface IntentScore {
  value: number
  signals: Record<string, number>
  method: string
}

export interface RoutingDecision {
  recommended_model_id: string
  tier: RoutingTier
  score: IntentScore
  rationale: string
  alternatives: RoutingAlternative[]
}

export interface PaginatedWorkloads {
  items: Workload[]
  total: number
  page: number
  page_size: number
}

export interface VarianceMetrics {
  mean_co2e: number
  mean_cost: number
  mean_latency: number
  record_count: number
}

export interface VarianceByClass {
  workload_class: WorkloadClass
  metrics: VarianceMetrics
}

export interface VarianceByModel {
  model_id: string
  metrics: VarianceMetrics
}

export interface VarianceHistogramBucket {
  bucket_start: number
  bucket_end: number
  count: number
}

export interface Policy {
  id: string
  name: string
  scope: string
  yaml_content: string
  created_at: string
  updated_at: string
  tenant_id: string
}

export interface DryRunSample {
  workload_id: string
  action: 'blocked' | 'modified' | 'allowed'
  reason: string
}

export interface DryRunResult {
  matched_workloads: number
  blocked_workloads: number
  modified_workloads: number
  sample_results: DryRunSample[]
}

export interface ReportSummary {
  period_from: string
  period_to: string
  total_workloads: number
  recommendations_issued: number
  data_requests_issued: number
  total_cost_savings_usd: number
  total_carbon_savings_kg: number
  avg_variance_cost: number | null
  avg_variance_carbon: number | null
  sla_compliance_pct: number | null
}

export interface ExportJob {
  id: string
  status: 'pending' | 'processing' | 'completed' | 'failed'
  format: 'pdf' | 'csv' | 'json'
  download_url: string | null
}

export interface ApiKey {
  id: string
  name: string
  prefix: string
  created_at: string
  last_used_at: string | null
}

export interface ApiKeyCreated extends ApiKey {
  key: string
}

export interface BusinessMetric {
  id: string
  tenant_id: string
  name: string
  unit: string
  description: string
}

export interface CostAttribution {
  id: string
  tenant_id: string
  metric_id: string
  period_start: string
  period_end: string
  total_cost_usd: number
  total_co2e_kg: number
  total_outcome_value: number
  cost_per_unit: number
  co2e_per_unit: number
  workload_count: number
  computed_at: string
}

export interface AttributionTrendPoint {
  week: string
  cost_per_unit: number
  co2e_per_unit: number
}

export interface ModeChange {
  id: string
  from_mode: OperationalMode
  to_mode: OperationalMode
  user_id: string
  reason: string
  changed_at: string
}

export type EdgeNodeStatus = 'online' | 'degraded' | 'offline'

export interface EdgeHeartbeat {
  id: string
  node_id: string
  received_at: string
  available_capacity_pct: number
  current_load_pct: number
  active_workload_ids: string[]
  metrics: Record<string, unknown>
}

export interface EdgeNode {
  id: string
  tenant_id: string
  name: string
  location: string
  region_code: string
  status: EdgeNodeStatus
  hardware_profile: unknown[]
  last_heartbeat_at: string | null
  registered_at: string
}

export interface EdgeNodeDetail extends EdgeNode {
  recent_heartbeats: EdgeHeartbeat[]
}

export interface EdgeWorkloadAssignment {
  id: string
  tenant_id: string
  workload_id: string
  node_id: string
  assigned_at: string
  status: string
  result_reported_at: string | null
}

export interface ExternalAccountLink {
  id: string
  provider: 'runpod'
  external_account_id: string
  status: 'connected' | 'syncing' | 'error' | 'revoked'
  last_synced_at: string | null
  last_sync_error: string | null
  pod_count: number
}

export interface Subscription {
  plan: TenantPlan
  status: 'active' | 'past_due' | 'canceled' | 'incomplete' | null
  current_period_end: string | null
  razorpay_customer_id: string | null
}

export interface CheckoutSessionResponse {
  checkout_url: string
}

export interface CancelSubscriptionResponse {
  status: string
}

// Workload Groups (§5.5 v2 portfolio scheduling)
export type ShardingStrategy = 'data_parallel' | 'model_parallel' | 'pipeline_parallel' | 'hybrid'

export type WorkloadGroupStatus =
  | 'collecting'
  | 'ready'
  | 'optimizing'
  | 'recommended'
  | 'running'
  | 'completed'
  | 'failed'
  | 'cancelled'
  | 'data_requested'

export interface WorkloadGroup {
  id: string
  tenant_id: string
  name: string
  sharding_strategy: ShardingStrategy
  shard_count: number
  co_location_required: boolean
  shared_sla: Record<string, unknown>
  status: WorkloadGroupStatus
  group_confidence: number | null
  created_at: string
  updated_at: string
}

export interface WorkloadGroupDetail {
  group: WorkloadGroup
  shards: Workload[]
}

export interface GroupRecommendationConfig {
  hardware_id: string
  hardware_model: string
  region: string
}

export interface GroupRecommendation {
  type: 'group_recommendation'
  id: string
  tenant_id: string
  group_id: string
  config: GroupRecommendationConfig
  per_shard_configs: Record<string, unknown> | null
  predicted_total_cost_usd: number
  predicted_total_co2e_kg: number
  predicted_total_egress_cost_usd: number
  confidence: number
  explanation: string
  naive_default_baseline: Record<string, unknown>
  counterfactual_alternatives: Record<string, unknown>
  generated_at: string
  created_at: string
  updated_at: string
}

export interface GroupDataRequest {
  type: 'group_data_request'
  id: string
  tenant_id: string
  group_id: string
  reason: string
  suggested_action: string
  blocking_shard_index: number | null
  details: Record<string, unknown>
  created_at: string
  updated_at: string
}

export type GroupRecommendationOrDataRequest = GroupRecommendation | GroupDataRequest
