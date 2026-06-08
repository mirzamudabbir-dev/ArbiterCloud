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
    mutationFn: () => post(`/api/v1/workloads/${workloadId}/recommendation/apply`, {}),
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
          className="rounded-[6px] bg-accent btn-primary-glow px-3 py-1.5 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] opacity-40 cursor-not-allowed"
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
      className="rounded-[6px] bg-accent btn-primary-glow px-3 py-1.5 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent disabled:opacity-50"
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

  const mode = modeData?.operational_mode ?? 'shadow'

  const { data, isLoading, isError } = useQuery<PaginatedWorkloads>({
    queryKey: ['workloads', { status: 'recommendation_ready' }],
    queryFn: () => get<PaginatedWorkloads>('/api/v1/workloads?status=recommendation_ready'),
  })

  return (
    <div className="space-y-4">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ recommendations ]</p>
      {mode === 'shadow' && (
        <div className="rounded border border-warn/30 bg-warn/5 px-4 py-3">
          <p className="font-mono text-[12px] text-warn">
            Shadow mode — recommendations generated but Apply is disabled.{' '}
            <Link to="/settings" className="underline text-ink-2 hover:text-ink transition-colors duration-[120ms]">
              Promote to advisory
            </Link>{' '}
            to start applying.
          </p>
        </div>
      )}

      {isLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}
      {isError && (
        <p role="alert" className="font-mono text-[11px] text-danger">
          Failed to load recommendations.
        </p>
      )}

      {data && data.items.length === 0 && (
        <div className="rounded border border-dashed border-line px-8 py-12 text-center space-y-2">
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4">[ § queue · empty ]</p>
          <p className="font-serif text-[16px] font-light text-ink-3">No recommendations waiting.</p>
          <p className="font-mono text-[11px] text-ink-4">Workloads in optimizing or profiling state will appear here.</p>
        </div>
      )}

      {data && data.items.length > 0 && (
        <div className="overflow-x-auto rounded border border-line">
          <table className="w-full">
            <thead>
              <tr className="border-b border-line">
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Workload</th>
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Class</th>
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Model</th>
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Region</th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Submitted</th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Action</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((w) => (
                <tr key={w.id} className="border-b border-line hover:bg-bg-2 transition-colors duration-[80ms]">
                  <td className="px-4 py-3">
                    <Link
                      to={`/workloads/${w.id}`}
                      className="font-mono text-[13px] text-accent hover:underline focus-visible:underline"
                    >
                      {w.id}
                    </Link>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge value={w.workload_class} variant="class" />
                  </td>
                  <td className="px-4 py-3 font-mono text-[13px] text-ink">{w.name}</td>
                  <td className="px-4 py-3 font-mono text-[13px] text-ink-3">
                    {w.allowed_regions.length > 0 ? w.allowed_regions[0] : '—'}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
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
