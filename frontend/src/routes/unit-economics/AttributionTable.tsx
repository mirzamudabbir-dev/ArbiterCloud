import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { CostAttribution } from '@/types/api'

export interface AttributionTableProps {
  metricId: string | null
}

function isoDate(d: Date): string {
  return d.toISOString().split('T')[0] ?? ''
}

function exportToCsv(rows: CostAttribution[]): void {
  const headers = [
    'Period Start',
    'Period End',
    'Total Cost (USD)',
    'Total CO₂e (kg)',
    'Total Outcomes',
    'Cost/Unit',
    'CO₂e/Unit',
    'Workload Count',
  ]
  const lines = rows.map((r) =>
    [
      r.period_start,
      r.period_end,
      r.total_cost_usd.toFixed(4),
      r.total_co2e_kg.toFixed(4),
      r.total_outcome_value.toFixed(2),
      r.cost_per_unit.toFixed(6),
      r.co2e_per_unit.toFixed(6),
      String(r.workload_count),
    ].join(',')
  )
  const csv = [headers.join(','), ...lines].join('\n')
  const blob = new Blob([csv], { type: 'text/csv' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = 'cost-attribution.csv'
  a.click()
  URL.revokeObjectURL(url)
}

const COL_HEADERS = [
  'Period',
  'Total cost',
  'Total CO₂e',
  'Total outcomes',
  'Cost/unit',
  'CO₂e/unit',
  'Workloads',
]

const DATE_INPUT_CLS = 'h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'

export default function AttributionTable({ metricId }: AttributionTableProps) {
  const today = isoDate(new Date())
  const thirtyDaysAgo = isoDate(new Date(Date.now() - 30 * 24 * 60 * 60 * 1000))

  const [from, setFrom] = useState(thirtyDaysAgo)
  const [to, setTo] = useState(today)

  const { data: rows = [], isLoading } = useQuery<CostAttribution[]>({
    queryKey: ['unit-economics', 'attribution', metricId, from, to],
    queryFn: () =>
      get<CostAttribution[]>(
        `/api/v1/unit-economics/attribution?metric_id=${metricId ?? ''}&from=${from}T00:00:00Z&to=${to}T23:59:59Z`
      ),
    enabled: Boolean(metricId),
  })

  return (
    <section aria-labelledby="attribution-table-heading" className="rounded-lg border border-line bg-bg-2 p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <p id="attribution-table-heading" className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ attribution · by · period ]
        </p>
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5">
            <label htmlFor="attr-from" className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3">From</label>
            <input
              id="attr-from"
              type="date"
              value={from}
              max={to}
              onChange={(e) => setFrom(e.target.value)}
              className={DATE_INPUT_CLS}
            />
          </div>
          <div className="flex items-center gap-1.5">
            <label htmlFor="attr-to" className="font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3">To</label>
            <input
              id="attr-to"
              type="date"
              value={to}
              min={from}
              onChange={(e) => setTo(e.target.value)}
              className={DATE_INPUT_CLS}
            />
          </div>
          <button
            type="button"
            onClick={() => rows.length > 0 && exportToCsv(rows)}
            disabled={rows.length === 0}
            className="rounded-[2px] border border-line-2 px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3 hover:text-ink hover:border-line transition-colors duration-[120ms] disabled:opacity-40 disabled:cursor-not-allowed"
          >
            Export CSV
          </button>
        </div>
      </div>

      {!metricId && (
        <p className="py-6 text-center font-mono text-[11px] text-ink-4">
          Select a metric above to view attribution data.
        </p>
      )}

      {metricId && isLoading && (
        <p className="py-6 text-center font-mono text-[11px] text-ink-4">Loading…</p>
      )}

      {metricId && !isLoading && rows.length === 0 && (
        <p className="py-6 text-center font-mono text-[11px] text-ink-4">
          No attribution computed for this period yet.
        </p>
      )}

      {rows.length > 0 && (
        <div className="overflow-x-auto rounded border border-line">
          <table className="w-full" aria-label="Cost attribution by period">
            <thead>
              <tr className="border-b border-line">
                {COL_HEADERS.map((h, i) => (
                  <th
                    key={h}
                    scope="col"
                    className={`px-4 py-3 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3 ${i > 0 ? 'text-right' : 'text-left'}`}
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id} className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
                  <td className="px-4 py-3 font-mono text-[13px] tabular-nums text-ink">
                    {r.period_start.split('T')[0]}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">${r.total_cost_usd.toFixed(2)}</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">{r.total_co2e_kg.toFixed(3)} kg</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">{r.total_outcome_value.toFixed(0)}</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">${r.cost_per_unit.toFixed(4)}</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">{r.co2e_per_unit.toFixed(6)} kg</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">{r.workload_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
