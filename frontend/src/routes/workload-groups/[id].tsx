import { useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type {
  WorkloadGroupDetail,
  WorkloadGroupStatus,
  ShardingStrategy,
  GroupRecommendationOrDataRequest,
} from '@/types/api'
import GroupShardTable from './GroupShardTable'
import GroupRecommendationPanel from './GroupRecommendationPanel'

const STATUS_COLOR: Record<WorkloadGroupStatus, string> = {
  collecting:    '#6b736d',
  ready:         '#6b736d',
  optimizing:    '#ffb86b',
  recommended:   '#7cffb2',
  running:       '#7cffb2',
  completed:     '#6b736d',
  failed:        '#ff7a6b',
  cancelled:     '#6b736d',
  data_requested:'#ffb86b',
}

const STRATEGY_LABEL: Record<ShardingStrategy, string> = {
  data_parallel:     'data-parallel',
  model_parallel:    'model-parallel',
  pipeline_parallel: 'pipeline-parallel',
  hybrid:            'hybrid',
}

function StatusBadge({ status }: { status: WorkloadGroupStatus }) {
  const color = STATUS_COLOR[status] ?? '#3d433f'
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="inline-block h-1 w-1 rounded-full"
        style={{ backgroundColor: color }}
        aria-hidden="true"
      />
      <span className="font-mono text-[11px]" style={{ color }}>
        {status.replace('_', ' ')}
      </span>
    </span>
  )
}

const SHOW_RECOMMENDATION: WorkloadGroupStatus[] = [
  'recommended',
  'running',
  'completed',
  'data_requested',
]

export default function WorkloadGroupDetailPage() {
  const { id } = useParams<{ id: string }>()

  const {
    data: detail,
    isLoading,
    isError,
  } = useQuery<WorkloadGroupDetail>({
    queryKey: ['workload-groups', id],
    queryFn: () => get<WorkloadGroupDetail>(`/api/v1/workload-groups/${id}`),
    refetchInterval: 10_000,
    enabled: !!id,
  })

  const showRec = detail && SHOW_RECOMMENDATION.includes(detail.group.status)

  const {
    data: recData,
    isLoading: recLoading,
  } = useQuery<GroupRecommendationOrDataRequest>({
    queryKey: ['workload-groups', id, 'recommendation'],
    queryFn: () =>
      get<GroupRecommendationOrDataRequest>(`/api/v1/workload-groups/${id}/recommendation`),
    enabled: !!id && !!showRec,
    retry: false,
  })

  if (isLoading) {
    return <p className="font-mono text-[11px] text-ink-4">Loading group…</p>
  }

  if (isError || !detail) {
    return (
      <p role="alert" className="font-mono text-[11px] text-danger">
        Failed to load workload group.
      </p>
    )
  }

  const { group, shards } = detail

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="space-y-1">
        <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ workload groups / detail ]
        </p>
        <div className="flex flex-wrap items-baseline gap-3">
          <h1 className="font-serif text-[22px] font-light text-ink">{group.name}</h1>
          <StatusBadge status={group.status} />
        </div>
        <div className="flex flex-wrap gap-4 pt-1">
          <span className="rounded border border-line px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.08em] text-ink-3">
            {STRATEGY_LABEL[group.sharding_strategy] ?? group.sharding_strategy}
          </span>
          <span className="font-mono text-[11px] text-ink-3">
            {group.shard_count} shards
          </span>
          <span className="font-mono text-[11px] text-ink-3">
            co-location:{' '}
            <span style={{ color: group.co_location_required ? 'var(--accent)' : 'var(--ink-3)' }}>
              {group.co_location_required ? 'required' : 'optional'}
            </span>
          </span>
          {group.group_confidence !== null && (
            <span className="font-mono text-[11px] text-ink-3">
              confidence:{' '}
              <span
                style={{
                  color:
                    group.group_confidence >= 0.7
                      ? 'var(--accent)'
                      : group.group_confidence >= 0.5
                        ? 'var(--warn)'
                        : 'var(--danger)',
                }}
              >
                {Math.round(group.group_confidence * 100)}%
              </span>
            </span>
          )}
        </div>
      </div>

      {/* Shards table */}
      <div className="space-y-2">
        <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ shards ]</p>
        <GroupShardTable shards={shards} />
      </div>

      {/* Joint recommendation / data request */}
      {showRec && (
        <div className="space-y-2">
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
            [ optimization result ]
          </p>
          {recLoading && (
            <p className="font-mono text-[11px] text-ink-4">Loading recommendation…</p>
          )}
          {recData && <GroupRecommendationPanel result={recData} />}
        </div>
      )}

      {/* Pending states */}
      {!showRec && (
        <div className="space-y-2">
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
            [ optimization result ]
          </p>
          <div className="flex items-center gap-2 rounded border border-dashed border-line px-4 py-4">
            <span
              className="inline-block h-1.5 w-1.5 rounded-full"
              style={{ backgroundColor: 'var(--ink-4)' }}
              aria-hidden="true"
            />
            <p className="font-mono text-[11px] text-ink-4">
              {group.status === 'optimizing'
                ? 'MILP solver running — check back shortly.'
                : 'Waiting for all shards to be profiled before optimizing.'}
            </p>
          </div>
        </div>
      )}
    </div>
  )
}
