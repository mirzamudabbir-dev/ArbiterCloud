import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import { type CarbonSSEEvent } from '@/lib/sse'

interface RegionRead {
  id: string
  code: string
  name: string
  country: string
}

interface Props {
  liveUpdates: Map<string, CarbonSSEEvent>
}

function intensityBg(v: number): string {
  if (v < 100) return 'bg-green-800 text-green-100'
  if (v <= 300) return 'bg-yellow-700 text-yellow-100'
  return 'bg-red-700 text-red-100'
}

function intensityText(v: number): string {
  if (v < 100) return 'Low'
  if (v <= 300) return 'Medium'
  return 'High'
}

export default function GridIntensityMap({ liveUpdates }: Props) {
  const { data: regions, isLoading } = useQuery<RegionRead[]>({
    queryKey: ['carbon-regions'],
    queryFn: () => get<RegionRead[]>('/api/v1/carbon/regions'),
    staleTime: 60 * 1000,
  })

  if (isLoading) {
    return (
      <div className="rounded-xl border border-surface-border bg-surface-raised p-6">
        <p className="text-sm text-content-muted">Loading regions…</p>
      </div>
    )
  }

  return (
    <div className="rounded-xl border border-surface-border bg-surface-raised p-6">
      <h2 className="mb-4 text-sm font-semibold text-content-primary">
        Grid Intensity by Region
        <span className="ml-2 inline-block h-2 w-2 animate-pulse rounded-full bg-green-400" />
      </h2>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-content-muted">
              <th className="pb-2 pr-4 font-medium">Region</th>
              <th className="pb-2 pr-4 font-medium">Country</th>
              <th className="pb-2 pr-4 font-medium">Intensity (gCO₂/kWh)</th>
              <th className="pb-2 font-medium">Band</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-surface-border">
            {(regions ?? []).map((r) => {
              const live = liveUpdates.get(r.code)
              const value = live?.gco2_per_kwh ?? null
              return (
                <tr key={r.id} className="text-content-primary">
                  <td className="py-1.5 pr-4 font-mono text-xs">{r.code}</td>
                  <td className="py-1.5 pr-4 text-content-muted">{r.country}</td>
                  <td className="py-1.5 pr-4 tabular-nums">
                    {value !== null ? value.toFixed(1) : '—'}
                  </td>
                  <td className="py-1.5">
                    {value !== null ? (
                      <span
                        className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${intensityBg(value)}`}
                      >
                        {intensityText(value)}
                      </span>
                    ) : (
                      <span className="text-content-muted">—</span>
                    )}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}
