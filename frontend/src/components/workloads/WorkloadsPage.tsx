import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { PaginatedWorkloads, WorkloadClass, WorkloadStatus } from '@/types/api'
import StatusBadge from '@/components/shared/StatusBadge'
import Select from '@/components/shared/Select'

const WORKLOAD_CLASSES: WorkloadClass[] = [
  'latency_critical_inference',
  'background_inference',
  'training',
  'fine_tuning',
  'eval_experiment',
]

const WORKLOAD_STATUSES: WorkloadStatus[] = [
  'pending',
  'analyzing',
  'ready',
  'recommendation_ready',
  'data_requested',
  'running',
  'completed',
  'failed',
]

const PAGE_SIZE = 20

const INPUT_CLS = 'h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'

export default function WorkloadsPage() {
  const navigate = useNavigate()
  const [page, setPage] = useState(1)
  const [classFilter, setClassFilter] = useState<WorkloadClass | ''>('')
  const [statusFilter, setStatusFilter] = useState<WorkloadStatus | ''>('')
  const [search, setSearch] = useState('')

  const params = new URLSearchParams({ page: String(page), page_size: String(PAGE_SIZE) })
  if (classFilter) params.set('workload_class', classFilter)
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
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ workloads ]</p>
      <div className="flex flex-wrap items-center gap-3">
        <input
          type="search"
          aria-label="Search workloads"
          placeholder="Search by model or ID…"
          value={search}
          onChange={(e) => { setSearch(e.target.value); handleFilterChange() }}
          className={INPUT_CLS}
        />

        <Select
          aria-label="Filter by class"
          value={classFilter}
          onChange={(v) => { setClassFilter(v as WorkloadClass | ''); handleFilterChange() }}
          options={[
            { value: '', label: 'All classes' },
            ...WORKLOAD_CLASSES.map((c) => ({ value: c, label: c.replace(/_/g, ' ') })),
          ]}
          className={INPUT_CLS}
        />

        <Select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(v) => { setStatusFilter(v as WorkloadStatus | ''); handleFilterChange() }}
          options={[
            { value: '', label: 'All statuses' },
            ...WORKLOAD_STATUSES.map((s) => ({ value: s, label: s.replace(/_/g, ' ') })),
          ]}
          className={INPUT_CLS}
        />

        {data && (
          <span className="ml-auto font-mono text-[11px] text-ink-3">
            {data.total} workload{data.total !== 1 ? 's' : ''}
          </span>
        )}
      </div>

      {isLoading && (
        <p className="font-mono text-[11px] text-ink-4">Loading…</p>
      )}

      {isError && (
        <p role="alert" className="font-mono text-[11px] text-danger">
          Failed to load workloads.
        </p>
      )}

      {data && (
        <>
          <div className="overflow-x-auto rounded border border-line">
            <table className="w-full">
              <thead>
                <tr className="border-b border-line">
                  <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">ID</th>
                  <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Class</th>
                  <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Status</th>
                  <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Name</th>
                  <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Regions</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Submitted</th>
                </tr>
              </thead>
              <tbody>
                {data.items.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">
                      No workloads found.
                    </td>
                  </tr>
                )}
                {data.items.map((w) => (
                  <tr
                    key={w.id}
                    onClick={() => navigate(`/workloads/${w.id}`)}
                    className="cursor-pointer border-b border-line hover:bg-bg-2 transition-colors duration-[80ms]"
                    tabIndex={0}
                    role="link"
                    aria-label={`View workload ${w.id}`}
                    onKeyDown={(e) => { if (e.key === 'Enter') navigate(`/workloads/${w.id}`) }}
                  >
                    <td className="px-4 py-3 font-mono text-[13px] text-ink">{w.id}</td>
                    <td className="px-4 py-3"><StatusBadge value={w.workload_class} variant="class" /></td>
                    <td className="px-4 py-3"><StatusBadge value={w.status} variant="status" /></td>
                    <td className="px-4 py-3 font-mono text-[13px] text-ink">{w.name}</td>
                    <td className="px-4 py-3 font-mono text-[13px] text-ink-3">
                      {w.allowed_regions.length > 0 ? w.allowed_regions.join(', ') : '—'}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                      {new Date(w.created_at).toLocaleDateString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="flex items-center justify-end gap-4">
              <span className="font-mono text-[11px] tabular-nums text-ink-3">
                {(page - 1) * PAGE_SIZE + 1}–{Math.min(page * PAGE_SIZE, data.total)} of {data.total}
              </span>
              <div className="flex items-center gap-3">
                <button
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                  aria-label="Previous page"
                  className="font-mono text-[11px] text-ink-3 transition-colors duration-[120ms] hover:text-ink disabled:text-ink-4 disabled:cursor-not-allowed"
                >
                  ←
                </button>
                <button
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page === totalPages}
                  aria-label="Next page"
                  className="font-mono text-[11px] text-ink-3 transition-colors duration-[120ms] hover:text-ink disabled:text-ink-4 disabled:cursor-not-allowed"
                >
                  →
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}
