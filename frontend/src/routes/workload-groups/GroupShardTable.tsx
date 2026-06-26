import type { Workload, WorkloadStatus } from '@/types/api'

export interface GroupShardTableProps {
  shards: Workload[]
}

const STATUS_COLOR: Record<WorkloadStatus, string> = {
  pending:              '#6b736d',
  analyzing:            '#ffb86b',
  ready:                '#6b736d',
  recommendation_ready: '#7cffb2',
  data_requested:       '#ffb86b',
  running:              '#7cffb2',
  completed:            '#6b736d',
  failed:               '#ff7a6b',
}

function ShardStatusBadge({ status }: { status: WorkloadStatus }) {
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

export default function GroupShardTable({ shards }: GroupShardTableProps) {
  const sorted = [...shards].sort((a, b) => (a.shard_index ?? 0) - (b.shard_index ?? 0))

  return (
    <div className="overflow-x-auto rounded border border-line">
      <table className="w-full" aria-label="Group shards">
        <thead>
          <tr className="border-b border-line">
            <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              #
            </th>
            <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              Name
            </th>
            <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              Class
            </th>
            <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              Data location
            </th>
            <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              Data (GB)
            </th>
            <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              Status
            </th>
          </tr>
        </thead>
        <tbody>
          {sorted.map((shard) => (
            <tr
              key={shard.id}
              className="border-b border-line last:border-0 hover:bg-bg-2 transition-colors duration-[80ms]"
            >
              <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                {shard.shard_index ?? '—'}
              </td>
              <td className="px-4 py-3 font-mono text-[13px] text-ink">{shard.name}</td>
              <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                {shard.workload_class.replace(/_/g, ' ')}
              </td>
              <td className="px-4 py-3 font-mono text-[13px] text-ink-2">{shard.data_location}</td>
              <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-2">
                {shard.data_size_gb.toLocaleString()}
              </td>
              <td className="px-4 py-3">
                <ShardStatusBadge status={shard.status} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
