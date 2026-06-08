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

function intensityColor(v: number): string {
  if (v < 100) return 'var(--accent)'
  if (v <= 300) return 'var(--warn)'
  return 'var(--danger)'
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
      <div className="rounded-lg border border-line bg-bg-2 p-5">
        <p className="font-mono text-[11px] text-ink-4">Loading regions…</p>
      </div>
    )
  }

  return (
    <div className="rounded-lg border border-line bg-bg-2 p-5">
      <div className="mb-4 flex items-center gap-2">
        <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ grid · intensity by region ]
        </p>
        <span
          className="inline-block h-1 w-1 rounded-full"
          style={{ backgroundColor: 'var(--accent)', animation: 'pulse 1.6s ease-in-out infinite' }}
          aria-label="Live"
        />
      </div>
      <div className="overflow-x-auto">
        <table className="w-full">
          <thead>
            <tr className="border-b border-line">
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Region</th>
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Country</th>
              <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Intensity (gCO₂/kWh)</th>
              <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Band</th>
            </tr>
          </thead>
          <tbody>
            {(regions ?? []).map((r) => {
              const live = liveUpdates.get(r.code)
              const value = live?.gco2_per_kwh ?? null
              return (
                <tr key={r.id} className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
                  <td className="px-4 py-3 font-mono text-[13px] text-ink">{r.code}</td>
                  <td className="px-4 py-3 font-mono text-[13px] text-ink-3">{r.country}</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink">
                    {value !== null ? value.toFixed(1) : '—'}
                  </td>
                  <td className="px-4 py-3">
                    {value !== null ? (
                      <span
                        className="font-mono text-[11px]"
                        style={{ color: intensityColor(value) }}
                      >
                        {intensityText(value)}
                      </span>
                    ) : (
                      <span className="font-mono text-[11px] text-ink-4">—</span>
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
