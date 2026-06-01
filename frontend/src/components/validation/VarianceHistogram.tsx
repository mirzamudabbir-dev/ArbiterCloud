import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
  ReferenceArea,
  ResponsiveContainer,
} from 'recharts'
import type { VarianceHistogramBucket } from '@/types/api'

export interface VarianceHistogramProps {
  buckets: VarianceHistogramBucket[]
}

function fmtPct(n: number): string {
  return `${(n * 100).toFixed(0)}%`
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

export default function VarianceHistogram({ buckets }: VarianceHistogramProps) {
  const chartData = buckets.map((b) => ({
    label: `${fmtPct(b.bucket_start)}–${fmtPct(b.bucket_end)}`,
    count: b.count,
    bucket_start: b.bucket_start,
    bucket_end: b.bucket_end,
  }))

  return (
    <div>
      <div aria-hidden="true">
        <ResponsiveContainer width="100%" height={220}>
          <BarChart data={chartData} margin={{ top: 4, right: 8, left: 0, bottom: 0 }}>
            <CartesianGrid horizontal vertical={false} stroke="var(--line)" />
            <XAxis dataKey="label" tick={TICK_STYLE} axisLine={false} tickLine={false} />
            <YAxis tick={TICK_STYLE} axisLine={false} tickLine={false} />
            <Tooltip
              contentStyle={TOOLTIP_STYLE}
              formatter={(value: number) => [value, 'Runs']}
              labelFormatter={(label) => `Variance ${label}`}
            />
            <ReferenceArea
              x1={`${fmtPct(0.2)}–${fmtPct(0.3)}`}
              x2={`${fmtPct(0.4)}–${fmtPct(0.5)}`}
              fill="var(--warn)"
              fillOpacity={0.08}
              label={{ value: '>25% — demotion risk', position: 'insideTopRight', fontSize: 10, fill: '#ffb86b', fontFamily: "'JetBrains Mono', monospace" }}
            />
            <ReferenceLine
              x={`${fmtPct(0.0)}–${fmtPct(0.1)}`}
              stroke="var(--accent)"
              strokeDasharray="4 2"
              strokeOpacity={0.5}
            />
            <Bar dataKey="count" fill="var(--line-2)" radius={0} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <details className="mt-2">
        <summary className="cursor-pointer font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4 hover:text-ink-3 transition-colors duration-[120ms]">
          view data table
        </summary>
        <table className="mt-2 w-full" aria-label="Variance distribution data">
          <thead>
            <tr className="border-b border-line">
              <th className="pb-1 pr-4 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Variance bucket</th>
              <th className="pb-1 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Run count</th>
            </tr>
          </thead>
          <tbody>
            {buckets.map((b) => (
              <tr key={`${b.bucket_start}-${b.bucket_end}`} className="border-b border-line">
                <td className="py-1 pr-4 font-mono text-[11px] tabular-nums text-ink-3">
                  {fmtPct(b.bucket_start)} – {fmtPct(b.bucket_end)}
                </td>
                <td className="py-1 text-right font-mono text-[11px] tabular-nums text-ink">{b.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  )
}
