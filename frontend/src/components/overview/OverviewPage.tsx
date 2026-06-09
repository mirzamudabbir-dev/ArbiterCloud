import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import KpiCard from './KpiCard'
import PipelineDiagram from './PipelineDiagram'

interface ReportSummary {
  total_cost_savings_usd: number
  total_carbon_savings_kg: number
  recommendations_issued: number
}

interface VarianceWindow {
  mean_co2e: number
  mean_cost: number
  mean_latency: number
  record_count: number
}

interface ValidationSummary {
  sustained_variance: number
  variance_7d: VarianceWindow
  variance_30d: VarianceWindow
  variance_90d: VarianceWindow
}

function fmtUsd(n: number): string {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(n)
}

function fmtPct(n: number): string {
  return `${(n * 100).toFixed(1)}%`
}

export default function OverviewPage() {
  const now = new Date()
  const thirtyDaysAgo = new Date(now.getTime() - 30 * 24 * 60 * 60 * 1000)

  const { data: report } = useQuery<ReportSummary>({
    queryKey: ['reports-summary'],
    queryFn: () =>
      get<ReportSummary>(
        `/api/v1/reports/summary?from=${thirtyDaysAgo.toISOString()}&to=${now.toISOString()}`
      ),
  })

  const { data: validation } = useQuery<ValidationSummary>({
    queryKey: ['validation-summary'],
    queryFn: () => get<ValidationSummary>('/api/v1/validation/summary'),
  })

  return (
    <div className="space-y-6">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ overview ]</p>
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          label="Cost Saved (30d)"
          value={report ? fmtUsd(report.total_cost_savings_usd) : '—'}
          description="vs naive-default baseline"
        />
        <KpiCard
          label="CO₂e Saved (30d)"
          value={report ? report.total_carbon_savings_kg.toFixed(1) : '—'}
          unit="kg"
          description="vs naive-default baseline"
        />
        <KpiCard
          label="Recs Applied (this week)"
          value={report?.recommendations_issued ?? '—'}
        />
        <KpiCard
          label="Variance (30d mean CO₂e)"
          value={validation ? fmtPct(validation.variance_30d.mean_co2e) : '—'}
          description={`sustained: ${validation ? fmtPct(validation.sustained_variance) : '—'}`}
        />
      </div>

      <PipelineDiagram />
    </div>
  )
}
