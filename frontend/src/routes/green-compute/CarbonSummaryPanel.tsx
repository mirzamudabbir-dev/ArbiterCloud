import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import CarbonTrendChart from '@/components/charts/CarbonTrendChart'
import FulcrumGlyph from '@/components/shared/FulcrumGlyph'

interface ReportSummary {
  total_carbon_savings_kg: number
  total_cost_savings_usd: number
  recommendations_issued: number
  period_from: string
  period_to: string
}

interface Props {
  onSavingsKg: (kg: number) => void
}

function buildDateRange(daysBack: number): { from: string; to: string } {
  const now = new Date()
  const from = new Date(now.getTime() - daysBack * 24 * 60 * 60 * 1000)
  return { from: from.toISOString(), to: now.toISOString() }
}

function fmtUsd(n: number): string {
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(n)
}

export default function CarbonSummaryPanel({ onSavingsKg }: Props) {
  const { from: from30, to: to30 } = buildDateRange(30)
  const { from: from90, to: to90 } = buildDateRange(90)

  const { data: summary30 } = useQuery<ReportSummary>({
    queryKey: ['reports-summary', '30d'],
    queryFn: () =>
      get<ReportSummary>(`/api/v1/reports/summary?from=${from30}&to=${to30}`),
    staleTime: 5 * 60 * 1000,
  })

  const { data: summary90 } = useQuery<ReportSummary>({
    queryKey: ['reports-summary', '90d'],
    queryFn: () =>
      get<ReportSummary>(`/api/v1/reports/summary?from=${from90}&to=${to90}`),
    staleTime: 5 * 60 * 1000,
  })

  const savedKg = summary90?.total_carbon_savings_kg ?? 0
  if (savedKg > 0) onSavingsKg(savedKg)

  const trendData = [
    { date: '90d', co2e_kg: summary90?.total_carbon_savings_kg ?? 0 },
    { date: '30d', co2e_kg: summary30?.total_carbon_savings_kg ?? 0 },
  ]

  return (
    <div className="rounded-lg border border-line bg-bg-2 p-5">
      <p className="mb-4 flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        <FulcrumGlyph size={16} />
        [ carbon · savings summary ]
      </p>
      <div className="mb-6 grid grid-cols-2 gap-4 sm:grid-cols-3">
        <Stat
          label="CO₂e Saved (30d)"
          value={summary30 ? `${summary30.total_carbon_savings_kg.toFixed(1)} kg` : '—'}
        />
        <Stat
          label="CO₂e Saved (90d)"
          value={summary90 ? `${summary90.total_carbon_savings_kg.toFixed(1)} kg` : '—'}
        />
        <Stat
          label="Cost Saved (30d)"
          value={summary30 ? fmtUsd(summary30.total_cost_savings_usd) : '—'}
        />
      </div>
      <CarbonTrendChart data={trendData} label="CO₂e savings vs naive baseline (kg)" />
    </div>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">{label}</p>
      <p className="font-serif text-[22px] font-light tabular-nums text-ink leading-none">{value}</p>
    </div>
  )
}
