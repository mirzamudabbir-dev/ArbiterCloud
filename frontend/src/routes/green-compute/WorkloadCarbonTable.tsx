import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'

interface WorkloadRead {
  id: string
  name: string
  workload_class: string
  data_size_gb: number
  status: string
}

interface ValidationByClass {
  workload_class: string
  mean_co2e: number
  mean_cost: number
  record_count: number
}

const VARIANCE_WARN_THRESHOLD = 0.25

export default function WorkloadCarbonTable() {
  const { data: workloads } = useQuery<WorkloadRead[]>({
    queryKey: ['workloads', 'completed'],
    queryFn: () => get<WorkloadRead[]>('/api/v1/workloads?status=completed'),
    staleTime: 2 * 60 * 1000,
  })

  const { data: byClass } = useQuery<ValidationByClass[]>({
    queryKey: ['validation-by-class'],
    queryFn: () => get<ValidationByClass[]>('/api/v1/validation/by-class'),
    staleTime: 5 * 60 * 1000,
  })

  const varianceByClass = new Map<string, number>(
    (byClass ?? []).map((v) => [v.workload_class, v.mean_co2e]),
  )

  return (
    <div className="rounded-xl border border-surface-border bg-surface-raised p-6">
      <h2 className="mb-4 text-sm font-semibold text-content-primary">
        Workload Carbon Variance
      </h2>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-content-muted">
              <th className="pb-2 pr-4 font-medium">Workload</th>
              <th className="pb-2 pr-4 font-medium">Class</th>
              <th className="pb-2 pr-4 font-medium">Data Size</th>
              <th className="pb-2 font-medium">CO₂e Variance</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-surface-border">
            {(workloads ?? []).slice(0, 20).map((w) => {
              const variance = varianceByClass.get(w.workload_class) ?? null
              const isHigh = variance !== null && Math.abs(variance) > VARIANCE_WARN_THRESHOLD
              return (
                <tr key={w.id} className="text-content-primary">
                  <td className="py-1.5 pr-4 font-medium">{w.name}</td>
                  <td className="py-1.5 pr-4 text-xs text-content-muted">{w.workload_class}</td>
                  <td className="py-1.5 pr-4 tabular-nums text-content-muted">
                    {w.data_size_gb.toFixed(1)} GB
                  </td>
                  <td className={`py-1.5 tabular-nums ${isHigh ? 'font-semibold text-red-400' : 'text-content-muted'}`}>
                    {variance !== null ? `${(variance * 100).toFixed(1)}%` : '—'}
                  </td>
                </tr>
              )
            })}
            {(workloads ?? []).length === 0 && (
              <tr>
                <td colSpan={4} className="py-4 text-center text-content-muted">
                  No completed workloads yet
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
