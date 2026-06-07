import { useEffect } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { get, post } from '@/lib/api'
import type { ApiError } from '@/lib/api'
import type { RoutingDecision, RoutingTier, TenantMode, WorkloadStatus, RecommendationConfig, EdgeNode } from '@/types/api'

const ELIGIBLE_STATUSES: WorkloadStatus[] = [
  'recommendation_ready',
  'data_requested',
  'running',
  'completed',
  'failed',
]

const TIER_DOT: Record<RoutingTier, string> = {
  simple:   'var(--accent)',
  moderate: 'var(--warn)',
  complex:  'var(--danger)',
}

const TIER_TEXT: Record<RoutingTier, string> = {
  simple:   'var(--accent)',
  moderate: 'var(--warn)',
  complex:  'var(--danger)',
}

export interface RoutingDecisionPanelProps {
  workloadId: string
  workloadStatus: WorkloadStatus
  recommendationConfig?: RecommendationConfig
}

export default function RoutingDecisionPanel({ workloadId, workloadStatus, recommendationConfig }: RoutingDecisionPanelProps) {
  const eligible = ELIGIBLE_STATUSES.includes(workloadStatus)

  const { data: modeData } = useQuery<TenantMode>({
    queryKey: ['tenants', 'me', 'mode'],
    queryFn: () => get<TenantMode>('/api/v1/tenants/me/mode'),
  })

  const isShadow = modeData?.operational_mode === 'shadow'

  const isEdge = recommendationConfig?.node_type === 'edge'
  const edgeNodeId = recommendationConfig?.edge_node_id ?? null

  const { data: edgeNode } = useQuery<EdgeNode>({
    queryKey: ['edge', 'nodes', edgeNodeId],
    queryFn: () => get<EdgeNode>(`/api/v1/edge/nodes/${edgeNodeId}`),
    enabled: isEdge && Boolean(edgeNodeId),
  })

  const { data, isPending, isError, error, mutate } = useMutation<RoutingDecision, ApiError>({
    mutationFn: () => post<RoutingDecision>(`/api/v1/workloads/${workloadId}/route`, {}),
  })

  useEffect(() => {
    if (eligible) mutate()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [workloadId])

  if (!eligible) return null

  const tierLabel = (tier: RoutingTier) => tier.charAt(0).toUpperCase() + tier.slice(1)

  return (
    <section
      aria-labelledby="routing-heading"
      className="rounded border border-line bg-bg-2 p-5"
    >
      <p
        id="routing-heading"
        className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3"
      >
        [ routing · decision ]
      </p>

      {isPending && (
        <div role="status" aria-label="Loading routing decision" className="space-y-3">
          <div className="h-4 w-24 rounded-[2px] bg-bg-3 animate-pulse" />
          <div className="h-1.5 w-48 rounded-full bg-bg-3 animate-pulse" />
          <div className="h-4 w-full rounded-[2px] bg-bg-3 animate-pulse" />
        </div>
      )}

      {isError && (
        <p role="alert" className="font-mono text-[11px] text-danger">
          {error.detail ?? 'Failed to load routing decision.'}
        </p>
      )}

      {data && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <span
              className="inline-flex items-center gap-1.5"
              aria-label={`Tier: ${tierLabel(data.tier)}`}
            >
              <span
                className="inline-block h-1 w-1 rounded-full"
                style={{ backgroundColor: TIER_DOT[data.tier] }}
                aria-hidden="true"
              />
              <span
                className="font-mono text-[12px]"
                style={{ color: TIER_TEXT[data.tier] }}
              >
                {tierLabel(data.tier)}
              </span>
            </span>

            {isEdge && (
              <span
                className="rounded-[3px] border border-line px-1.5 py-0.5 font-mono text-[11px] text-ink-3"
                aria-label={edgeNode ? `Edge node: ${edgeNode.name}` : 'Edge node'}
              >
                edge{edgeNode ? `: ${edgeNode.name}` : ''}
              </span>
            )}

            <div className="flex items-center gap-2">
              <div
                className="h-1.5 w-32 overflow-hidden rounded-full"
                style={{ backgroundColor: 'var(--line-2)' }}
                role="meter"
                aria-valuenow={Math.round(data.score * 100)}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label="Complexity score"
              >
                <div
                  className="h-full rounded-full"
                  style={{ width: `${Math.round(data.score * 100)}%`, backgroundColor: 'var(--ink-3)' }}
                  aria-hidden="true"
                />
              </div>
              <span className="font-mono text-[13px] tabular-nums text-ink-3">
                {data.score.toFixed(2)}
              </span>
            </div>
          </div>

          <div>
            <p className="mb-0.5 font-mono text-[10px] uppercase tracking-[0.08em] text-ink-3">Recommended model</p>
            <p className="font-mono text-[13px] text-ink">{data.recommended_model_id}</p>
          </div>

          <div>
            <p className="mb-0.5 font-mono text-[10px] uppercase tracking-[0.08em] text-ink-3">Rationale</p>
            <p className="font-mono text-[12px] text-ink-2">{data.rationale}</p>
          </div>

          {data.alternatives.length > 0 && (
            <div>
              <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.08em] text-ink-3">Alternatives</p>
              <ul className="space-y-1">
                {data.alternatives.map((alt) => (
                  <li key={alt.model_id} className="flex items-center gap-3">
                    <span className="font-mono text-[13px] text-ink">{alt.model_id}</span>
                    <span className="font-mono text-[11px] text-ink-3">
                      cost weight {alt.cost_weight.toFixed(2)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      <div className="mt-4">
        <button
          type="button"
          onClick={() => mutate()}
          disabled={isShadow || isPending}
          title={isShadow ? 'Re-routing is disabled in shadow mode' : undefined}
          className="rounded-[2px] border border-line-2 px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3 transition-colors duration-[120ms] hover:text-ink hover:border-line disabled:cursor-not-allowed disabled:opacity-40"
        >
          Re-route
        </button>
      </div>
    </section>
  )
}
