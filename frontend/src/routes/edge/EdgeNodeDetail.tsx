import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { EdgeNodeDetail, EdgeNodeStatus, EdgeWorkloadAssignment } from '@/types/api'

const STATUS_STYLES: Record<EdgeNodeStatus, string> = {
  online: 'bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300',
  degraded: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900 dark:text-yellow-300',
  offline: 'bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-300',
}

function NodeStatusBadge({ status }: { status: string }) {
  const style = STATUS_STYLES[status as EdgeNodeStatus] ?? 'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300'
  return (
    <span className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium ${style}`}>
      {status.charAt(0).toUpperCase() + status.slice(1)}
    </span>
  )
}

function CapacityGauge({ label, value }: { label: string; value: number }) {
  const pct = Math.round(Math.min(100, Math.max(0, value)))
  const color = pct >= 80 ? 'bg-red-500' : pct >= 50 ? 'bg-yellow-500' : 'bg-green-500'
  return (
    <div className="flex flex-col gap-1">
      <div className="flex items-center justify-between text-xs text-gray-500 dark:text-gray-400">
        <span>{label}</span>
        <span className="tabular-nums font-medium text-gray-900 dark:text-gray-100">{pct}%</span>
      </div>
      <div
        className="h-2 w-full overflow-hidden rounded-full bg-gray-200 dark:bg-gray-700"
        role="meter"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
        aria-label={label}
      >
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} aria-hidden="true" />
      </div>
    </div>
  )
}

function StatTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border border-gray-200 p-3 dark:border-gray-700">
      <p className="text-xs text-gray-500 dark:text-gray-400">{label}</p>
      <p className="mt-0.5 font-mono text-sm font-medium text-gray-900 dark:text-gray-100">{value}</p>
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
    return <p className="text-sm text-gray-500 dark:text-gray-400">Loading node…</p>
  }

  if (isError || !node) {
    return (
      <p role="alert" className="text-sm text-red-600 dark:text-red-400">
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
      <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
        <Link to="/edge" className="hover:underline focus-visible:underline">
          Edge Nodes
        </Link>
        <span>/</span>
        <span className="font-mono text-gray-700 dark:text-gray-300">{node.name}</span>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">{node.name}</h2>
        <NodeStatusBadge status={node.status} />
        <span className="text-sm text-gray-500 dark:text-gray-400">{node.location}</span>
        <span className="font-mono text-sm text-gray-500 dark:text-gray-400">{node.region_code}</span>
      </div>

      {latestHeartbeat && (
        <section
          aria-labelledby="capacity-heading"
          className="rounded-lg border border-gray-200 p-5 dark:border-gray-700"
        >
          <h3 id="capacity-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
            Capacity
          </h3>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <CapacityGauge label="Available capacity" value={latestHeartbeat.available_capacity_pct} />
            <CapacityGauge label="Current load" value={latestHeartbeat.current_load_pct} />
          </div>
        </section>
      )}

      {metricEntries.length > 0 && (
        <section
          aria-labelledby="metrics-heading"
          className="rounded-lg border border-gray-200 p-5 dark:border-gray-700"
        >
          <h3 id="metrics-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
            Latest metrics
          </h3>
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
          className="rounded-lg border border-gray-200 p-5 dark:border-gray-700"
        >
          <h3 id="active-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
            Active workloads
          </h3>
          <ul className="space-y-1">
            {latestHeartbeat.active_workload_ids.map((wid) => (
              <li key={wid}>
                <Link
                  to={`/workloads/${wid}`}
                  className="font-mono text-sm text-blue-600 hover:underline dark:text-blue-400"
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
        className="rounded-lg border border-gray-200 p-5 dark:border-gray-700"
      >
        <h3 id="assignments-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
          Assignments
        </h3>
        {nodeAssignments.length === 0 ? (
          <p className="text-sm text-gray-500 dark:text-gray-400">No assignments for this node.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm" aria-label="Node assignments">
              <thead>
                <tr className="border-b border-gray-200 text-left text-xs font-medium uppercase tracking-wide text-gray-500 dark:border-gray-700 dark:text-gray-400">
                  <th className="pb-2 pr-4">Workload</th>
                  <th className="pb-2 pr-4">Assigned at</th>
                  <th className="pb-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
                {nodeAssignments.map((a) => (
                  <tr key={a.id}>
                    <td className="py-2 pr-4">
                      <Link
                        to={`/workloads/${a.workload_id}`}
                        className="font-mono text-blue-600 hover:underline dark:text-blue-400"
                      >
                        {a.workload_id}
                      </Link>
                    </td>
                    <td className="py-2 pr-4 tabular-nums text-gray-600 dark:text-gray-400">
                      {relativeTime(a.assigned_at)}
                    </td>
                    <td className="py-2 text-gray-700 dark:text-gray-300">{a.status}</td>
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
