import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import SystemHealthCard from '@/components/admin/SystemHealthCard'

interface ServiceHealth {
  name: string
  status: string
  metric_label: string
  metric_value: string
  last_checked_at: string
}

interface SystemHealthResponse {
  services: ServiceHealth[]
  any_degraded: boolean
}

export default function SystemPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['admin', 'system'],
    queryFn: () => get<SystemHealthResponse>('/api/v1/admin/system'),
    refetchInterval: 30_000,
  })

  return (
    <div className="space-y-5 max-w-4xl">
      <h1 className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        [ admin · system ]
      </h1>

      {data?.any_degraded && (
        <div className="rounded-[4px] border border-warn/30 bg-warn/5 px-4 py-3 font-mono text-[12px] text-warn">
          One or more services are degraded or down.
        </div>
      )}

      {isLoading ? (
        <p className="font-mono text-[11px] text-ink-4">Checking services…</p>
      ) : (
        <div className="grid grid-cols-2 gap-4">
          {data?.services.map((svc) => (
            <SystemHealthCard
              key={svc.name}
              name={svc.name}
              status={svc.status}
              metricLabel={svc.metric_label}
              metricValue={svc.metric_value}
              lastCheckedAt={svc.last_checked_at}
            />
          ))}
        </div>
      )}
    </div>
  )
}
