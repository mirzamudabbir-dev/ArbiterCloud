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
            <CartesianGrid strokeDasharray="3 3" className="stroke-gray-200 dark:stroke-gray-700" />
            <XAxis
              dataKey="label"
              tick={{ fontSize: 11 }}
              className="text-gray-500 dark:text-gray-400"
            />
            <YAxis tick={{ fontSize: 11 }} className="text-gray-500 dark:text-gray-400" />
            <Tooltip
              formatter={(value: number) => [value, 'Runs']}
              labelFormatter={(label) => `Variance ${label}`}
              contentStyle={{ fontSize: 12 }}
            />
            {/* >25% region — auto-demotion trigger zone */}
            <ReferenceArea
              x1={`${fmtPct(0.2)}–${fmtPct(0.3)}`}
              x2={`${fmtPct(0.4)}–${fmtPct(0.5)}`}
              fill="#fef3c7"
              fillOpacity={0.5}
              label={{ value: '>25% — demotion risk', position: 'insideTopRight', fontSize: 11 }}
            />
            {/* Ideal = zero variance */}
            <ReferenceLine x={`${fmtPct(0.0)}–${fmtPct(0.1)}`} stroke="#6366f1" strokeDasharray="4 2" />
            <Bar dataKey="count" fill="#6366f1" radius={[3, 3, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>

      {/* Accessible data table */}
      <details className="mt-2">
        <summary className="cursor-pointer text-xs text-gray-500 hover:text-gray-700 dark:text-gray-400 dark:hover:text-gray-200">
          View data table
        </summary>
        <table className="mt-2 w-full text-xs" aria-label="Variance distribution data">
          <thead>
            <tr className="text-left text-gray-500 dark:text-gray-400">
              <th className="py-1 pr-4 font-medium">Variance bucket</th>
              <th className="py-1 font-medium">Run count</th>
            </tr>
          </thead>
          <tbody>
            {buckets.map((b) => (
              <tr key={`${b.bucket_start}-${b.bucket_end}`} className="border-t border-gray-100 dark:border-gray-800">
                <td className="py-1 pr-4 tabular-nums">
                  {fmtPct(b.bucket_start)} – {fmtPct(b.bucket_end)}
                </td>
                <td className="py-1 tabular-nums">{b.count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </div>
  )
}
