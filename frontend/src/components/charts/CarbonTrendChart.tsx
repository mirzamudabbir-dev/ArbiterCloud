import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts'
import FulcrumGlyph from '@/components/shared/FulcrumGlyph'

interface DataPoint {
  date: string
  co2e_kg: number
}

interface Props {
  data: DataPoint[]
  label: string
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

export default function CarbonTrendChart({ data, label }: Props) {
  return (
    <div>
      <p className="mb-2 flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        <FulcrumGlyph size={16} />
        {label}
      </p>
      <ResponsiveContainer width="100%" height={220}>
        <LineChart data={data} margin={{ top: 4, right: 16, bottom: 0, left: 0 }}>
          <CartesianGrid horizontal vertical={false} stroke="var(--line)" />
          <XAxis
            dataKey="date"
            tick={TICK_STYLE}
            axisLine={false}
            tickLine={false}
          />
          <YAxis
            tick={TICK_STYLE}
            axisLine={false}
            tickLine={false}
            width={48}
            tickFormatter={(v: number) => `${v.toFixed(0)}kg`}
          />
          <Tooltip
            contentStyle={TOOLTIP_STYLE}
            formatter={(v: number) => [`${v.toFixed(2)} kg CO₂e`, 'CO₂e']}
          />
          <Line
            type="monotone"
            dataKey="co2e_kg"
            stroke="var(--accent)"
            strokeWidth={2}
            dot={false}
            activeDot={{ r: 3, fill: 'var(--accent)', strokeWidth: 0 }}
            style={{ filter: 'drop-shadow(0 0 6px rgba(124,255,178,0.4))' }}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
