import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'

interface WorkloadRead {
  id: string
  name: string
  workload_class: string
  data_size_gb: number
  status: string
}

interface PaginatedWorkloadRead {
  items: WorkloadRead[]
  total: number
  page: number
}

interface ValidationByClass {
  workload_class: string
  metrics: {
    mean_co2e: number
    mean_cost: number
    mean_latency: number
    record_count: number
  }
}

const VARIANCE_WARN_THRESHOLD = 0.25

export default function WorkloadCarbonTable() {
  const { data } = useQuery<PaginatedWorkloadRead>({
    queryKey: ['workloads', 'completed'],
    queryFn: () => get<PaginatedWorkloadRead>('/api/v1/workloads?status=completed'),
    staleTime: 2 * 60 * 1000,
  })
  const workloads = data?.items ?? []

  const { data: byClass } = useQuery<ValidationByClass[]>({
    queryKey: ['validation-by-class'],
    queryFn: () => get<ValidationByClass[]>('/api/v1/validation/by-class'),
    staleTime: 5 * 60 * 1000,
  })

  const varianceByClass = new Map<string, number>(
    (byClass ?? []).map((v) => [v.workload_class, v.metrics.mean_co2e]),
  )

  return (
    <div className="rounded-lg border border-line bg-bg-2 p-5">
      <p className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        [ workloads · carbon variance ]
      </p>
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-line">
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Workload</th>
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Class</th>
              <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Data Size</th>
              <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">CO₂e Variance</th>
            </tr>
          </thead>
          <tbody>
            {workloads.slice(0, 20).map((w) => {
              const variance = varianceByClass.get(w.workload_class) ?? null
              const isHigh = variance !== null && Math.abs(variance) > VARIANCE_WARN_THRESHOLD
              return (
                <tr key={w.id} className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
                  <td className="px-4 py-3 font-mono text-[13px] text-ink">{w.name}</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">{w.workload_class}</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                    {w.data_size_gb.toFixed(1)} GB
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums" style={{ color: isHigh ? 'var(--danger)' : 'var(--ink-3)' }}>
                    {variance !== null ? `${(variance * 100).toFixed(1)}%` : '—'}
                  </td>
                </tr>
              )
            })}
            {workloads.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">
                  No completed workloads yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
