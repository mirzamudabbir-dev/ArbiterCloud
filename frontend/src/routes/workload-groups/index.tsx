import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { get } from '@/lib/api'
import type { WorkloadGroup, WorkloadGroupStatus, ShardingStrategy } from '@/types/api'

function relativeTime(iso: string): string {
  const diff = Math.floor((Date.now() - new Date(iso).getTime()) / 1000)
  if (diff < 60) return `${diff}s ago`
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`
  if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`
  return `${Math.floor(diff / 86400)}d ago`
}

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

function ConfidencePill({ value }: { value: number | null }) {
  if (value === null) return <span className="font-mono text-[11px] text-ink-4">—</span>
  const pct = Math.round(value * 100)
  const color = value >= 0.7 ? '#7cffb2' : value >= 0.5 ? '#ffb86b' : '#ff7a6b'
  return (
    <span className="font-mono text-[13px] tabular-nums" style={{ color }}>
      {pct}%
    </span>
  )
}

export default function WorkloadGroupsPage() {
  // Backend returns a flat list from GET /workload-groups (no pagination for MVP).
  // We query it as an array and handle both array and paginated shapes.
  const { data, isLoading, isError } = useQuery<WorkloadGroup[]>({
    queryKey: ['workload-groups'],
    queryFn: () => get<WorkloadGroup[]>('/api/v1/workload-groups'),
    refetchInterval: 15_000,
  })

  if (isLoading) {
    return <p className="font-mono text-[11px] text-ink-4">Loading groups…</p>
  }

  if (isError) {
    return (
      <p role="alert" className="font-mono text-[11px] text-danger">
        Failed to load workload groups.
      </p>
    )
  }

  const groups = data ?? []

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ workload groups ]
        </p>
      </div>

      {groups.length === 0 ? (
        <div className="rounded border border-dashed border-line px-8 py-12 text-center space-y-2">
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4">
            [ § no groups ]
          </p>
          <p className="font-serif text-[16px] font-light text-ink-3">
            No workload groups submitted yet.
          </p>
          <p className="font-mono text-[11px] text-ink-4">
            Submit a sharded training job via the API or CLI to create a group.
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto rounded border border-line">
          <table className="w-full" aria-label="Workload groups">
            <thead>
              <tr className="border-b border-line">
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  Name
                </th>
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  Strategy
                </th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  Shards
                </th>
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  Status
                </th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  Confidence
                </th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  Created
                </th>
              </tr>
            </thead>
            <tbody>
              {groups.map((group) => (
                <tr
                  key={group.id}
                  className="border-b border-line hover:bg-bg-2 transition-colors duration-[80ms]"
                >
                  <td className="px-4 py-3 font-mono text-[13px]">
                    <Link
                      to={`/workload-groups/${group.id}`}
                      className="transition-colors duration-[120ms]"
                      style={{ color: 'var(--accent)' }}
                    >
                      {group.name}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <span className="rounded border border-line px-2 py-0.5 font-mono text-[10px] uppercase tracking-[0.08em] text-ink-3">
                      {STRATEGY_LABEL[group.sharding_strategy] ?? group.sharding_strategy}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-2">
                    {group.shard_count}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={group.status} />
                  </td>
                  <td className="px-4 py-3 text-right">
                    <ConfidencePill value={group.group_confidence} />
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-[11px] tabular-nums text-ink-3">
                    {relativeTime(group.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
