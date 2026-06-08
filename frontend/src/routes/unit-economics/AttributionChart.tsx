import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { AttributionTrendPoint, BusinessMetric } from '@/types/api'
import Select from '@/components/shared/Select'
import FulcrumGlyph from '@/components/shared/FulcrumGlyph'

export interface AttributionChartProps {
  selectedMetricId: string | null
  onMetricChange: (id: string) => void
}

const TICK_STYLE = {
  fontSize: 10,
  fontFamily: "'JetBrains Mono', ui-monospace, monospace",
  fill: '#6b736d',
}

const TOOLTIP_STYLE = {
  backgroundColor: 'var(--bg-3)',
  border: '1px solid var(--line-2)',
  borderRadius: '2px',
  fontFamily: "'JetBrains Mono', ui-monospace, monospace",
  fontSize: 11,
  color: 'var(--ink)',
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
    <section aria-labelledby="attribution-chart-heading" className="rounded-lg border border-line bg-bg-2 p-5">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <p id="attribution-chart-heading" className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          <FulcrumGlyph size={16} />
          [ cost · per · unit · trend ]
        </p>
        <div>
          <label htmlFor="metric-selector" className="sr-only">Select metric</label>
          <Select
            id="metric-selector"
            value={selectedMetricId ?? ''}
            onChange={(v) => { if (v) onMetricChange(v) }}
            options={[
              { value: '', label: 'Select a metric…' },
              ...metrics.map((m) => ({ value: m.id, label: m.name })),
            ]}
            className="h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]"
          />
        </div>
      </div>

      {!selectedMetricId && (
        <p className="py-8 text-center font-mono text-[11px] text-ink-4">
          Select a metric above to view the trend.
        </p>
      )}

      {selectedMetricId && isLoading && (
        <p className="py-8 text-center font-mono text-[11px] text-ink-4">Loading…</p>
      )}

      {selectedMetricId && !isLoading && trend.length === 0 && (
        <p className="py-8 text-center font-mono text-[11px] text-ink-4">
          No attribution data yet for this metric.
        </p>
      )}

      {trend.length > 0 && (
        <>
          <div className="mb-3 flex gap-6">
            <span className="font-mono text-[11px] text-ink-3">── Cost/unit (USD)</span>
            <span className="font-mono text-[11px]" style={{ color: 'var(--accent)' }}>── CO₂e/unit (kg)</span>
          </div>
          <ResponsiveContainer width="100%" height={240}>
            <LineChart data={trend} margin={{ top: 4, right: 24, bottom: 0, left: 0 }}>
              <CartesianGrid horizontal vertical={false} stroke="var(--line)" />
              <XAxis
                dataKey="week"
                tick={TICK_STYLE}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                yAxisId="cost"
                orientation="left"
                tick={TICK_STYLE}
                axisLine={false}
                tickLine={false}
                width={56}
                tickFormatter={(v: number) => `$${v.toFixed(3)}`}
              />
              <YAxis
                yAxisId="co2e"
                orientation="right"
                tick={TICK_STYLE}
                axisLine={false}
                tickLine={false}
                width={64}
                tickFormatter={(v: number) => `${v.toFixed(5)}kg`}
              />
              <Tooltip
                contentStyle={TOOLTIP_STYLE}
                formatter={(value: number, name: string) =>
                  name === 'cost_per_unit'
                    ? [`$${value.toFixed(4)}`, 'Cost/unit']
                    : [`${value.toFixed(6)} kg`, 'CO₂e/unit']
                }
              />
              <Line
                yAxisId="cost"
                type="monotone"
                dataKey="cost_per_unit"
                stroke="var(--ink-3)"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4, fill: 'var(--ink-3)' }}
              />
              <Line
                yAxisId="co2e"
                type="monotone"
                dataKey="co2e_per_unit"
                stroke="var(--accent)"
                strokeWidth={2}
                dot={false}
                activeDot={{ r: 4, fill: 'var(--accent)' }}
                style={{ filter: 'drop-shadow(0 0 6px rgba(124,255,178,0.4))' }}
              />
            </LineChart>
          </ResponsiveContainer>
        </>
      )}
    </section>
  )
}
