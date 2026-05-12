import { useEffect } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { get, post } from '@/lib/api'
import type { ApiError } from '@/lib/api'
import type { RoutingDecision, RoutingTier, TenantMode, WorkloadStatus, RecommendationConfig, EdgeNode } from '@/types/api'

const ELIGIBLE_STATUSES: WorkloadStatus[] = [
  'recommendation_ready',
  'data_request',
  'executing',
  'completed',
  'failed',
]

const TIER_STYLES: Record<RoutingTier, string> = {
  simple: 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900 dark:text-emerald-300',
  moderate: 'bg-amber-100 text-amber-700 dark:bg-amber-900 dark:text-amber-300',
  complex: 'bg-orange-100 text-orange-700 dark:bg-orange-900 dark:text-orange-300',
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

  const isShadow = modeData?.mode === 'shadow'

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
      className="rounded-lg border border-gray-200 p-5 dark:border-gray-700"
    >
      <h3
        id="routing-heading"
        className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100"
      >
        Routing decision
      </h3>

      {isPending && (
        <div role="status" aria-label="Loading routing decision" className="animate-pulse space-y-3">
          <div className="h-5 w-24 rounded bg-gray-200 dark:bg-gray-700" />
          <div className="h-2 w-48 rounded-full bg-gray-200 dark:bg-gray-700" />
          <div className="h-4 w-full rounded bg-gray-200 dark:bg-gray-700" />
        </div>
      )}

      {isError && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {error.detail ?? 'Failed to load routing decision.'}
        </p>
      )}

      {data && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-3">
            <span
              className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium ${TIER_STYLES[data.tier]}`}
              aria-label={`Tier: ${tierLabel(data.tier)}`}
            >
              {tierLabel(data.tier)}
            </span>
            {isEdge && (
              <span
                className="inline-flex items-center rounded px-2 py-0.5 text-xs font-medium bg-purple-100 text-purple-700 dark:bg-purple-900 dark:text-purple-300"
                aria-label={edgeNode ? `Edge node: ${edgeNode.name}` : 'Edge node'}
              >
                Edge{edgeNode ? `: ${edgeNode.name}` : ''}
              </span>
            )}
            <div className="flex items-center gap-2">
              <div
                className="h-2 w-32 overflow-hidden rounded-full bg-gray-200 dark:bg-gray-700"
                role="meter"
                aria-valuenow={Math.round(data.score * 100)}
                aria-valuemin={0}
                aria-valuemax={100}
                aria-label="Complexity score"
              >
                <div
                  className="h-full rounded-full bg-blue-500"
                  style={{ width: `${Math.round(data.score * 100)}%` }}
                  aria-hidden="true"
                />
              </div>
              <span className="tabular-nums text-sm text-gray-700 dark:text-gray-300">
                {data.score.toFixed(2)}
              </span>
            </div>
          </div>

          <div>
            <p className="text-xs text-gray-500 dark:text-gray-400">Recommended model</p>
            <p className="mt-0.5 font-mono text-sm text-gray-800 dark:text-gray-200">
              {data.recommended_model_id}
            </p>
          </div>

          <div>
            <p className="text-xs text-gray-500 dark:text-gray-400">Rationale</p>
            <p className="mt-0.5 text-sm text-gray-700 dark:text-gray-300">{data.rationale}</p>
          </div>

          {data.alternatives.length > 0 && (
            <div>
              <p className="mb-1 text-xs text-gray-500 dark:text-gray-400">Alternatives</p>
              <ul className="space-y-1">
                {data.alternatives.map((alt) => (
                  <li key={alt.model_id} className="flex items-center gap-2 text-sm">
                    <span className="font-mono text-gray-800 dark:text-gray-200">{alt.model_id}</span>
                    <span className="text-gray-500 dark:text-gray-400">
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
          className="rounded px-3 py-1.5 text-xs font-medium transition-colors
            enabled:bg-gray-100 enabled:text-gray-700 enabled:hover:bg-gray-200
            enabled:dark:bg-gray-800 enabled:dark:text-gray-300 enabled:dark:hover:bg-gray-700
            disabled:cursor-not-allowed disabled:opacity-40"
        >
          Re-route
        </button>
      </div>
    </section>
  )
}
