import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { get } from '@/lib/api'
import type { EdgeNode, EdgeNodeStatus } from '@/types/api'

function relativeTime(iso: string | null): string {
  if (!iso) return 'never'
  const diff = Math.floor((Date.now() - new Date(iso).getTime()) / 1000)
  if (diff < 60) return `${diff}s ago`
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`
  return `${Math.floor(diff / 3600)}h ago`
}

const STATUS_DOT: Record<EdgeNodeStatus, string> = {
  online:   '#7cffb2',
  degraded: '#ffb86b',
  offline:  '#ff7a6b',
}

const STATUS_TEXT: Record<EdgeNodeStatus, string> = {
  online:   '#6b736d',
  degraded: '#ffb86b',
  offline:  '#ff7a6b',
}

function NodeStatusBadge({ status }: { status: string }) {
  const s = status as EdgeNodeStatus
  const dot  = STATUS_DOT[s]  ?? '#3d433f'
  const text = STATUS_TEXT[s] ?? '#6b736d'
  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="inline-block h-1 w-1 rounded-full"
        style={{ backgroundColor: dot }}
        aria-hidden="true"
      />
      <span className="font-mono text-[11px]" style={{ color: text }}>
        {status}
      </span>
    </span>
  )
}

export default function EdgeNodesPage() {
  const { data: nodes, isLoading, isError } = useQuery<EdgeNode[]>({
    queryKey: ['edge', 'nodes'],
    queryFn: () => get<EdgeNode[]>('/api/v1/edge/nodes'),
    refetchInterval: 30_000,
  })

  if (isLoading) {
    return <p className="font-mono text-[11px] text-ink-4">Loading edge nodes…</p>
  }

  if (isError) {
    return (
      <p role="alert" className="font-mono text-[11px] text-danger">
        Failed to load edge nodes.
      </p>
    )
  }

  if (!nodes || nodes.length === 0) {
    return (
      <div className="space-y-4">
        <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ edge · nodes ]</p>
        <div className="rounded border border-dashed border-line px-8 py-12 text-center space-y-2">
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4">[ § no nodes ]</p>
          <p className="font-serif text-[16px] font-light text-ink-3">No edge nodes registered.</p>
          <p className="font-mono text-[11px] text-ink-4">See the registration guide to connect your first node.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ edge · nodes ]</p>
      <div className="overflow-x-auto rounded border border-line">
        <table className="w-full" aria-label="Edge nodes">
          <thead>
            <tr className="border-b border-line">
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Name</th>
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Location</th>
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Region</th>
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Status</th>
              <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Last heartbeat</th>
            </tr>
          </thead>
          <tbody>
            {nodes.map((node) => (
              <tr key={node.id} className="border-b border-line hover:bg-bg-2 transition-colors duration-[80ms]">
                <td className="px-4 py-3 font-mono text-[13px] text-ink">
                  <Link
                    to={`/edge/${node.id}`}
                    className="transition-colors duration-[120ms]"
                    style={{ color: 'var(--accent)' }}
                  >
                    {node.name}
                  </Link>
                </td>
                <td className="px-4 py-3 font-mono text-[13px] text-ink-3">{node.location}</td>
                <td className="px-4 py-3 font-mono text-[13px] text-ink-3">{node.region_code}</td>
                <td className="px-4 py-3">
                  <NodeStatusBadge status={node.status} />
                </td>
                <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                  {relativeTime(node.last_heartbeat_at)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
