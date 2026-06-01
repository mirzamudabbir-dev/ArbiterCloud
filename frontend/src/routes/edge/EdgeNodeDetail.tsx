import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { EdgeNodeDetail, EdgeNodeStatus, EdgeWorkloadAssignment } from '@/types/api'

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
        className="inline-block h-1.5 w-1.5 rounded-full"
        style={{ backgroundColor: dot }}
        aria-hidden="true"
      />
      <span className="font-mono text-[11px] uppercase tracking-[0.08em]" style={{ color: text }}>
        {status}
      </span>
    </span>
  )
}

function CapacityGauge({ label, value }: { label: string; value: number }) {
  const pct = Math.round(Math.min(100, Math.max(0, value)))
  const barColor = pct >= 80 ? 'var(--danger)' : pct >= 50 ? 'var(--warn)' : 'var(--accent)'
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-center justify-between">
        <span className="font-mono text-[11px] uppercase tracking-[0.06em] text-ink-4">{label}</span>
        <span className="font-mono text-[13px] tabular-nums text-ink">{pct}%</span>
      </div>
      <div
        className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--line-2)]"
        role="meter"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={label}
      >
        <div
          className="h-full rounded-full transition-all duration-[400ms]"
          style={{ width: `${pct}%`, backgroundColor: barColor }}
          aria-hidden="true"
        />
      </div>
    </div>
  )
}

function StatTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded border border-line bg-bg-3 p-3">
      <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4">{label}</p>
      <p className="mt-0.5 font-mono text-[13px] text-ink">{value}</p>
    </div>
  )
}

function relativeTime(iso: string): string {
  const diff = Math.floor((Date.now() - new Date(iso).getTime()) / 1000)
  if (diff < 60) return `${diff}s ago`
  if (diff < 3600) return `${Math.floor(diff / 60)}m ago`
  return `${Math.floor(diff / 3600)}h ago`
}

export default function EdgeNodeDetailPage() {
  const { id } = useParams<{ id: string }>()

  const { data: node, isLoading, isError } = useQuery<EdgeNodeDetail>({
    queryKey: ['edge', 'nodes', id],
    queryFn: () => get<EdgeNodeDetail>(`/api/v1/edge/nodes/${id}`),
    enabled: Boolean(id),
    refetchInterval: 15_000,
  })

  const { data: assignments } = useQuery<EdgeWorkloadAssignment[]>({
    queryKey: ['edge', 'assignments'],
    queryFn: () => get<EdgeWorkloadAssignment[]>('/api/v1/edge/assignments'),
    enabled: Boolean(id),
  })

  const nodeAssignments = assignments?.filter((a) => a.node_id === id) ?? []

  if (isLoading) {
    return <p className="font-mono text-[11px] text-ink-4">Loading node…</p>
  }

  if (isError || !node) {
    return (
      <p role="alert" className="font-mono text-[11px] text-danger">
        Edge node not found.
      </p>
    )
  }

  const latestHeartbeat = node.recent_heartbeats?.[0]

  const metricEntries = latestHeartbeat
    ? Object.entries(latestHeartbeat.metrics).map(([k, v]) => ({
        label: k.replace(/_/g, ' '),
        value: typeof v === 'number' ? v.toFixed(2) : String(v),
      }))
    : []

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 font-mono text-[11px] text-ink-4">
        <Link to="/edge" className="hover:text-ink-3 transition-colors duration-[120ms]">
          Edge Nodes
        </Link>
        <span>/</span>
        <span className="text-ink-3">{node.name}</span>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <p className="font-mono text-[13px] text-ink">{node.name}</p>
        <NodeStatusBadge status={node.status} />
        <span className="font-mono text-[12px] text-ink-4">{node.location}</span>
        <span className="font-mono text-[12px] text-ink-4">{node.region_code}</span>
      </div>

      {latestHeartbeat && (
        <section
          aria-labelledby="capacity-heading"
          className="rounded border border-line bg-bg-2 p-5"
        >
          <p id="capacity-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
            [ capacity ]
          </p>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <CapacityGauge label="Available capacity" value={latestHeartbeat.available_capacity_pct} />
            <CapacityGauge label="Current load" value={latestHeartbeat.current_load_pct} />
          </div>
        </section>
      )}

      {metricEntries.length > 0 && (
        <section
          aria-labelledby="metrics-heading"
          className="rounded border border-line bg-bg-2 p-5"
        >
          <p id="metrics-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
            [ latest · metrics ]
          </p>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {metricEntries.map(({ label, value }) => (
              <StatTile key={label} label={label} value={value} />
            ))}
          </div>
        </section>
      )}

      {latestHeartbeat && latestHeartbeat.active_workload_ids.length > 0 && (
        <section
          aria-labelledby="active-heading"
          className="rounded border border-line bg-bg-2 p-5"
        >
          <p id="active-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
            [ active · workloads ]
          </p>
          <ul className="space-y-1">
            {latestHeartbeat.active_workload_ids.map((wid) => (
              <li key={wid}>
                <Link
                  to={`/workloads/${wid}`}
                  className="font-mono text-[13px] transition-colors duration-[120ms]"
                  style={{ color: 'var(--accent)' }}
                >
                  {wid}
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section
        aria-labelledby="assignments-heading"
        className="rounded border border-line bg-bg-2 p-5"
      >
        <p id="assignments-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ assignments ]
        </p>
        {nodeAssignments.length === 0 ? (
          <p className="font-mono text-[11px] text-ink-4">No assignments for this node.</p>
        ) : (
          <div className="overflow-x-auto rounded border border-line">
            <table className="w-full" aria-label="Node assignments">
              <thead>
                <tr className="border-b border-line">
                  <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Workload</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Assigned at</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Status</th>
                </tr>
              </thead>
              <tbody>
                {nodeAssignments.map((a) => (
                  <tr key={a.id} className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
                    <td className="px-4 py-3">
                      <Link
                        to={`/workloads/${a.workload_id}`}
                        className="font-mono text-[13px] transition-colors duration-[120ms]"
                        style={{ color: 'var(--accent)' }}
                      >
                        {a.workload_id}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                      {relativeTime(a.assigned_at)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-[13px] text-ink-3">{a.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
