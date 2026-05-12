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
    <section aria-labelledby="attribution-table-heading" className="rounded-lg border border-gray-200 p-5 dark:border-gray-700">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h3 id="attribution-table-heading" className="text-sm font-semibold text-gray-900 dark:text-gray-100">
          Attribution by period
        </h3>
        <div className="flex items-center gap-2">
          <div className="flex items-center gap-1.5">
            <label htmlFor="attr-from" className="text-xs text-gray-500 dark:text-gray-400">From</label>
            <input
              id="attr-from"
              type="date"
              value={from}
              max={to}
              onChange={(e) => setFrom(e.target.value)}
              className="rounded border border-gray-300 bg-white px-2 py-1 text-xs text-gray-900
                focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500
                dark:border-gray-600 dark:bg-gray-900 dark:text-gray-100"
            />
          </div>
          <div className="flex items-center gap-1.5">
            <label htmlFor="attr-to" className="text-xs text-gray-500 dark:text-gray-400">To</label>
            <input
              id="attr-to"
              type="date"
              value={to}
              min={from}
              onChange={(e) => setTo(e.target.value)}
              className="rounded border border-gray-300 bg-white px-2 py-1 text-xs text-gray-900
                focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500
                dark:border-gray-600 dark:bg-gray-900 dark:text-gray-100"
            />
          </div>
          <button
            type="button"
            onClick={() => rows.length > 0 && exportToCsv(rows)}
            disabled={rows.length === 0}
            className="rounded px-2.5 py-1 text-xs font-medium transition-colors
              enabled:bg-gray-100 enabled:text-gray-700 enabled:hover:bg-gray-200
              enabled:dark:bg-gray-800 enabled:dark:text-gray-300 enabled:dark:hover:bg-gray-700
              disabled:cursor-not-allowed disabled:opacity-40"
          >
            Export CSV
          </button>
        </div>
      </div>

      {!metricId && (
        <p className="py-6 text-center text-sm text-gray-500 dark:text-gray-400">
          Select a metric above to view attribution data.
        </p>
      )}

      {metricId && isLoading && (
        <p className="py-6 text-center text-sm text-gray-400">Loading…</p>
      )}

      {metricId && !isLoading && rows.length === 0 && (
        <p className="py-6 text-center text-sm text-gray-500 dark:text-gray-400">
          No attribution computed for this period yet.
        </p>
      )}

      {rows.length > 0 && (
        <div className="overflow-x-auto">
          <table className="min-w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 dark:border-gray-700">
                {COL_HEADERS.map((h) => (
                  <th
                    key={h}
                    scope="col"
                    className="pb-2 pr-4 text-left text-xs font-medium text-gray-500 dark:text-gray-400"
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
              {rows.map((r) => (
                <tr key={r.id}>
                  <td className="py-2 pr-4 tabular-nums text-gray-700 dark:text-gray-300">
                    {r.period_start.split('T')[0]}
                  </td>
                  <td className="py-2 pr-4 tabular-nums">${r.total_cost_usd.toFixed(2)}</td>
                  <td className="py-2 pr-4 tabular-nums">{r.total_co2e_kg.toFixed(3)} kg</td>
                  <td className="py-2 pr-4 tabular-nums">{r.total_outcome_value.toFixed(0)}</td>
                  <td className="py-2 pr-4 tabular-nums">${r.cost_per_unit.toFixed(4)}</td>
                  <td className="py-2 pr-4 tabular-nums">{r.co2e_per_unit.toFixed(6)} kg</td>
                  <td className="py-2 tabular-nums">{r.workload_count}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
