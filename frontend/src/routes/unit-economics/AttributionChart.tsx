import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { AttributionTrendPoint, BusinessMetric } from '@/types/api'

export interface AttributionChartProps {
  selectedMetricId: string | null
  onMetricChange: (id: string) => void
}

export default function AttributionChart({ selectedMetricId, onMetricChange }: AttributionChartProps) {
  const { data: metrics = [] } = useQuery<BusinessMetric[]>({
    queryKey: ['unit-economics', 'metrics'],
    queryFn: () => get<BusinessMetric[]>('/api/v1/unit-economics/metrics'),
  })

  const { data: trend = [], isLoading } = useQuery<AttributionTrendPoint[]>({
    queryKey: ['unit-economics', 'trend', selectedMetricId],
    queryFn: () =>
      get<AttributionTrendPoint[]>(
        `/api/v1/unit-economics/attribution/trend?metric_id=${selectedMetricId ?? ''}`
      ),
    enabled: Boolean(selectedMetricId),
  })

  return (
    <section aria-labelledby="attribution-chart-heading" className="rounded-lg border border-gray-200 p-5 dark:border-gray-700">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h3 id="attribution-chart-heading" className="text-sm font-semibold text-gray-900 dark:text-gray-100">
          Cost per unit — trend
        </h3>
        <div>
          <label htmlFor="metric-selector" className="sr-only">Select metric</label>
          <select
            id="metric-selector"
            value={selectedMetricId ?? ''}
            onChange={(e) => { if (e.target.value) onMetricChange(e.target.value) }}
            className="rounded-md border border-gray-300 bg-white px-2 py-1 text-sm
              text-gray-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500
              dark:border-gray-600 dark:bg-gray-900 dark:text-gray-100"
          >
            <option value="">Select a metric…</option>
            {metrics.map((m) => (
              <option key={m.id} value={m.id}>{m.name}</option>
            ))}
          </select>
        </div>
      </div>

      {!selectedMetricId && (
        <p className="py-8 text-center text-sm text-gray-500 dark:text-gray-400">
          Select a metric above to view the trend.
        </p>
      )}

      {selectedMetricId && isLoading && (
        <p className="py-8 text-center text-sm text-gray-400">Loading…</p>
      )}

      {selectedMetricId && !isLoading && trend.length === 0 && (
        <p className="py-8 text-center text-sm text-gray-500 dark:text-gray-400">
          No attribution data yet for this metric.
        </p>
      )}

      {trend.length > 0 && (
        <ResponsiveContainer width="100%" height={240}>
          <LineChart data={trend} margin={{ top: 4, right: 24, bottom: 0, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="rgba(128,128,128,0.15)" />
            <XAxis
              dataKey="week"
              tick={{ fontSize: 11, fill: 'currentColor' }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              yAxisId="cost"
              orientation="left"
              tick={{ fontSize: 11, fill: 'currentColor' }}
              axisLine={false}
              tickLine={false}
              width={56}
              tickFormatter={(v: number) => `$${v.toFixed(3)}`}
            />
            <YAxis
              yAxisId="co2e"
              orientation="right"
              tick={{ fontSize: 11, fill: 'currentColor' }}
              axisLine={false}
              tickLine={false}
              width={64}
              tickFormatter={(v: number) => `${v.toFixed(5)}kg`}
            />
            <Tooltip
              contentStyle={{ fontSize: 12 }}
              formatter={(value: number, name: string) =>
                name === 'cost_per_unit'
                  ? [`$${value.toFixed(4)}`, 'Cost/unit']
                  : [`${value.toFixed(6)} kg`, 'CO₂e/unit']
              }
            />
            <Legend
              formatter={(value) => (value === 'cost_per_unit' ? 'Cost/unit (USD)' : 'CO₂e/unit (kg)')}
            />
            <Line
              yAxisId="cost"
              type="monotone"
              dataKey="cost_per_unit"
              stroke="#3b82f6"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
            />
            <Line
              yAxisId="co2e"
              type="monotone"
              dataKey="co2e_per_unit"
              stroke="#22c55e"
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
            />
          </LineChart>
        </ResponsiveContainer>
      )}
    </section>
  )
}
