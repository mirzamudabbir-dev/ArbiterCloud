import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { PaginatedWorkloads, WorkloadClass, WorkloadStatus } from '@/types/api'
import StatusBadge from '@/components/shared/StatusBadge'

const WORKLOAD_CLASSES: WorkloadClass[] = [
  'latency_critical_inference',
  'background_inference',
  'training',
  'fine_tuning',
  'eval_experiment',
]

const WORKLOAD_STATUSES: WorkloadStatus[] = [
  'pending',
  'profiling',
  'optimizing',
  'recommendation_ready',
  'data_request',
  'executing',
  'completed',
  'failed',
]

const PAGE_SIZE = 20

export default function WorkloadsPage() {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [classFilter, setClassFilter] = useState<WorkloadClass | ''>('')
  const [statusFilter, setStatusFilter] = useState<WorkloadStatus | ''>('')
  const [search, setSearch] = useState('')

  const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) })
  if (classFilter) params.set('class', classFilter)
  if (statusFilter) params.set('status', statusFilter)
  if (search.trim()) params.set('search', search.trim())

  const { data, isLoading, isError } = useQuery<PaginatedWorkloads>({
    queryKey: ['workloads', { class: classFilter, status: statusFilter, search, page }],
    queryFn: () => get<PaginatedWorkloads>(`/api/v1/workloads?${params.toString()}`),
  })

  const totalPages = data ? Math.ceil(data.total / PAGE_SIZE) : 1

  function handleFilterChange() {
    setPage(1)
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <input
          type="search"
          aria-label="Search workloads"
          placeholder="Search by model or ID…"
          value={search}
          onChange={(e) => { setSearch(e.target.value); handleFilterChange() }}
          className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
        />

        <select
          aria-label="Filter by class"
          value={classFilter}
          onChange={(e) => { setClassFilter(e.target.value as WorkloadClass | ''); handleFilterChange() }}
          className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
        >
          <option value="">All classes</option>
          {WORKLOAD_CLASSES.map((c) => (
            <option key={c} value={c}>{c.replace(/_/g, ' ')}</option>
          ))}
        </select>

        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => { setStatusFilter(e.target.value as WorkloadStatus | ''); handleFilterChange() }}
          className="rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
        >
          <option value="">All statuses</option>
          {WORKLOAD_STATUSES.map((s) => (
            <option key={s} value={s}>{s.replace(/_/g, ' ')}</option>
          ))}
        </select>

        {data && (
          <span className="ml-auto text-sm text-gray-500 dark:text-gray-400">
            {data.total} workload{data.total !== 1 ? 's' : ''}
          </span>
        )}
      </div>

      {isLoading && (
        <p className="text-sm text-gray-500 dark:text-gray-400">Loading…</p>
      )}

      {isError && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          Failed to load workloads.
        </p>
      )}

      {data && (
        <>
          <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
            <table className="w-full text-sm">
              <thead className="bg-gray-50 dark:bg-gray-800">
                <tr className="text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                  <th className="px-4 py-3">ID</th>
                  <th className="px-4 py-3">Class</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Regions</th>
                  <th className="px-4 py-3">Submitted</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                {data.items.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-gray-400">
                      No workloads found.
                    </td>
                  </tr>
                )}
                {data.items.map((w) => (
                  <tr
                    key={w.id}
                    onClick={() => navigate(`/workloads/${w.id}`)}
                    className="cursor-pointer hover:bg-gray-50 focus-visible:bg-gray-50 dark:hover:bg-gray-800/50"
                    tabIndex={0}
                    role="link"
                    aria-label={`View workload ${w.id}`}
                    onKeyDown={(e) => { if (e.key === 'Enter') navigate(`/workloads/${w.id}`) }}
                  >
                    <td className="px-4 py-3 font-mono text-gray-700 dark:text-gray-300">
                      {w.id}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={w.workload_class} variant="class" />
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge value={w.status} variant="status" />
                    </td>
                    <td className="px-4 py-3 text-gray-700 dark:text-gray-300">{w.name}</td>
                    <td className="px-4 py-3 font-mono text-gray-500 dark:text-gray-400">
                      {w.allowed_regions.length > 0 ? w.allowed_regions.join(', ') : '—'}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-gray-500 dark:text-gray-400">
                      {new Date(w.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-between">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="rounded-md border border-gray-300 px-3 py-1.5 text-sm disabled:opacity-40 dark:border-gray-600"
              >
                Previous
              </button>
              <span className="text-sm text-gray-500 dark:text-gray-400">
                Page {page} of {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="rounded-md border border-gray-300 px-3 py-1.5 text-sm disabled:opacity-40 dark:border-gray-600"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </div>
  )
}
