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

export default function EdgeNodesPage() {
  const { data: nodes, isLoading, isError } = useQuery<EdgeNode[]>({
    queryKey: ['edge', 'nodes'],
    queryFn: () => get<EdgeNode[]>('/api/v1/edge/nodes'),
    refetchInterval: 30_000,
  })

  if (isLoading) {
    return <p className="text-sm text-gray-500 dark:text-gray-400">Loading edge nodes…</p>
  }

  if (isError) {
    return (
      <p role="alert" className="text-sm text-red-600 dark:text-red-400">
        Failed to load edge nodes.
      </p>
    )
  }

  if (!nodes || nodes.length === 0) {
    return (
      <div className="space-y-4">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Edge Nodes</h2>
        <div className="rounded-lg border border-dashed border-gray-300 p-10 text-center dark:border-gray-600">
          <p className="text-sm font-medium text-gray-700 dark:text-gray-300">No edge nodes registered.</p>
          <p className="mt-1 text-xs text-gray-500 dark:text-gray-400">
            See the registration guide to connect your first node.
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Edge Nodes</h2>
      <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
        <table className="w-full text-sm" aria-label="Edge nodes">
          <thead>
            <tr className="border-b border-gray-200 bg-gray-50 text-left text-xs font-medium uppercase tracking-wide text-gray-500 dark:border-gray-700 dark:bg-gray-800 dark:text-gray-400">
              <th className="px-4 py-2">Name</th>
              <th className="px-4 py-2">Location</th>
              <th className="px-4 py-2">Region</th>
              <th className="px-4 py-2">Status</th>
              <th className="px-4 py-2">Last heartbeat</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200 dark:divide-gray-700">
            {nodes.map((node) => (
              <tr key={node.id} className="hover:bg-gray-50 dark:hover:bg-gray-800">
                <td className="px-4 py-3 font-medium text-gray-900 dark:text-gray-100">
                  <Link
                    to={`/edge/${node.id}`}
                    className="hover:underline focus-visible:underline"
                  >
                    {node.name}
                  </Link>
                </td>
                <td className="px-4 py-3 text-gray-600 dark:text-gray-400">{node.location}</td>
                <td className="px-4 py-3 font-mono text-gray-600 dark:text-gray-400">{node.region_code}</td>
                <td className="px-4 py-3">
                  <NodeStatusBadge status={node.status} />
                </td>
                <td className="px-4 py-3 tabular-nums text-gray-600 dark:text-gray-400">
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
