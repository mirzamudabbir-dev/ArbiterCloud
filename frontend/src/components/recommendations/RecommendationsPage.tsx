import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { get, post } from '@/lib/api'
import type { PaginatedWorkloads, TenantMode, OperationalMode } from '@/types/api'
import StatusBadge from '@/components/shared/StatusBadge'

const ADVISORY_PLUS: OperationalMode[] = ['advisory', 'gated', 'autonomous']

interface ApplyButtonProps {
  workloadId: string
  mode: OperationalMode
}

function ApplyButton({ workloadId, mode }: ApplyButtonProps) {
  const qc = useQueryClient()
  const canApply = ADVISORY_PLUS.includes(mode)

  const { mutate, isPending } = useMutation({
    mutationFn: () => post(`/api/v1/workloads/${workloadId}/execute`, {}),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['workloads'] })
    },
  })

  if (!canApply) {
    return (
      <span
        role="group"
        aria-label={`Apply disabled: not available in ${mode} mode. Go to Settings to promote.`}
        title={`Apply is not available in ${mode} mode. Go to Settings to promote.`}
        className="inline-block cursor-not-allowed"
      >
        <button
          disabled
          aria-disabled="true"
          className="rounded-md bg-indigo-400 px-3 py-1.5 text-sm font-medium text-white opacity-50 cursor-not-allowed"
        >
          Apply
        </button>
      </span>
    )
  }

  return (
    <button
      onClick={() => mutate()}
      disabled={isPending}
      className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 disabled:opacity-60"
    >
      {isPending ? 'Applying…' : 'Apply'}
    </button>
  )
}

export default function RecommendationsPage() {
  const { data: modeData } = useQuery<TenantMode>({
    queryKey: ['tenant-mode'],
    queryFn: () => get<TenantMode>('/api/v1/tenants/me/mode'),
  })

  const mode = modeData?.mode ?? 'shadow'

  const { data, isLoading, isError } = useQuery<PaginatedWorkloads>({
    queryKey: ['workloads', { status: 'recommendation_ready' }],
    queryFn: () => get<PaginatedWorkloads>('/api/v1/workloads?status=recommendation_ready'),
  })

  return (
    <div className="space-y-4">
      {mode === 'shadow' && (
        <div className="rounded-lg border border-yellow-300 bg-yellow-50 px-4 py-3 text-sm text-yellow-800 dark:border-yellow-700 dark:bg-yellow-950 dark:text-yellow-200">
          You are in <strong>shadow mode</strong>. Recommendations are generated but Apply is disabled.{' '}
          <Link to="/settings" className="font-medium underline">
            Promote to advisory
          </Link>{' '}
          to start applying.
        </div>
      )}

      {isLoading && <p className="text-sm text-gray-500 dark:text-gray-400">Loading…</p>}
      {isError && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          Failed to load recommendations.
        </p>
      )}

      {data && data.items.length === 0 && (
        <div className="rounded-lg border border-gray-200 px-6 py-10 text-center text-sm text-gray-400 dark:border-gray-700">
          No recommendations waiting. Workloads in optimizing or profiling state will appear here.
        </div>
      )}

      {data && data.items.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
          <table className="w-full text-sm">
            <thead className="bg-gray-50 dark:bg-gray-800">
              <tr className="text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                <th className="px-4 py-3">Workload</th>
                <th className="px-4 py-3">Class</th>
                <th className="px-4 py-3">Model</th>
                <th className="px-4 py-3">Region</th>
                <th className="px-4 py-3">Submitted</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
              {data.items.map((w) => (
                <tr key={w.id} className="hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td className="px-4 py-3">
                    <Link
                      to={`/workloads/${w.id}`}
                      className="font-mono text-indigo-600 hover:underline focus-visible:underline dark:text-indigo-400"
                    >
                      {w.id}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={w.workload_class} variant="class" />
                  </td>
                  <td className="px-4 py-3 text-gray-700 dark:text-gray-300">{w.name}</td>
                  <td className="px-4 py-3 font-mono text-gray-500 dark:text-gray-400">
                    {w.allowed_regions.length > 0 ? w.allowed_regions[0] : '—'}
                  </td>
                  <td className="px-4 py-3 tabular-nums text-gray-500 dark:text-gray-400">
                    {new Date(w.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <ApplyButton workloadId={w.id} mode={mode} />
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
