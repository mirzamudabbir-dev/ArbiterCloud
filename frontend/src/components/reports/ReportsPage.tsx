import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'
import { get, post } from '@/lib/api'
import type { ReportSummary, ExportJob } from '@/types/api'

function todayISO() {
  return new Date().toISOString().slice(0, 10)
}

function thirtyDaysAgoISO() {
  const d = new Date()
  d.setDate(d.getDate() - 30)
  return d.toISOString().slice(0, 10)
}

const INPUT_CLS = 'h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'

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

interface KpiCardProps {
  label: string
  value: string
  sub?: string
}

function KpiCard({ label, value, sub }: KpiCardProps) {
  return (
    <div className="rounded border border-line bg-bg-2 px-5 py-4 space-y-2">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">{label}</p>
      <p className="font-serif text-[28px] font-light tabular-nums text-ink leading-none">{value}</p>
      {sub && <p className="font-mono text-[11px] text-ink-3">{sub}</p>}
    </div>
  )
}

interface ExportButtonProps {
  format: 'csv' | 'pdf'
  from: string
  to: string
}

function ExportButton({ format, from, to }: ExportButtonProps) {
  const [jobId, setJobId] = useState<string | null>(null)

  const startExport = useMutation({
    mutationFn: () => post<ExportJob>('/api/v1/reports/export', { format, from, to }),
    onSuccess: (job) => setJobId(job.id),
  })

  const { data: job } = useQuery<ExportJob>({
    queryKey: ['export-job', jobId],
    queryFn: () => get<ExportJob>(`/api/v1/reports/exports/${jobId}`),
    enabled: !!jobId,
    refetchInterval: (query) =>
      query.state.data?.status === 'completed' ? false : 2000,
  })

  if (job?.status === 'completed' && job.download_url) {
    return (
      <a
        href={job.download_url}
        download
        className="inline-flex items-center rounded-[6px] border border-accent px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-accent hover:bg-accent/5 transition-colors duration-[180ms]"
      >
        Download {format.toUpperCase()} ↓
      </a>
    )
  }

  if (jobId && job?.status !== 'completed') {
    return (
      <button
        disabled
        className="inline-flex items-center gap-2 rounded-[2px] border border-line-2 px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-ink-4 opacity-70"
      >
        Generating {format.toUpperCase()}…
      </button>
    )
  }

  return (
    <button
      onClick={() => startExport.mutate()}
      disabled={startExport.isPending}
      className="rounded-[2px] border border-line-2 px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink hover:border-line transition-colors duration-[180ms] disabled:opacity-50"
    >
      Export {format.toUpperCase()}
    </button>
  )
}

export default function ReportsPage() {
  const [from, setFrom] = useState(thirtyDaysAgoISO())
  const [to, setTo] = useState(todayISO())
  const [appliedFrom, setAppliedFrom] = useState(from)
  const [appliedTo, setAppliedTo] = useState(to)

  const { data: summary, isLoading, isError } = useQuery<ReportSummary>({
    queryKey: ['reports-summary', appliedFrom, appliedTo],
    queryFn: () => get<ReportSummary>(`/api/v1/reports/summary?from=${appliedFrom}&to=${appliedTo}`),
  })

  const chartData = summary
    ? [
        { name: 'Cost Saved ($)', value: Number(summary.total_cost_savings_usd.toFixed(2)) },
        { name: 'CO₂e Saved (kg)', value: Number(summary.total_carbon_savings_kg.toFixed(1)) },
      ]
    : []

  return (
    <div className="space-y-6">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ reports ]</p>
      <div className="flex flex-wrap items-end gap-4">
        <div>
          <label htmlFor="report-from" className="mb-1 block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3">
            From
          </label>
          <input
            id="report-from"
            type="date"
            value={from}
            max={to}
            onChange={(e) => setFrom(e.target.value)}
            className={INPUT_CLS}
          />
        </div>
        <div>
          <label htmlFor="report-to" className="mb-1 block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3">
            To
          </label>
          <input
            id="report-to"
            type="date"
            value={to}
            min={from}
            onChange={(e) => setTo(e.target.value)}
            className={INPUT_CLS}
          />
        </div>
        <button
          onClick={() => {
            setAppliedFrom(from)
            setAppliedTo(to)
          }}
          className="rounded-[6px] bg-accent btn-primary-glow px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] focus-visible:outline-none"
        >
          Apply
        </button>
      </div>

      {isLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}
      {isError && (
        <p role="alert" className="font-mono text-[11px] text-danger">
          Failed to load report data.
        </p>
      )}

      {summary && (
        <>
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <KpiCard
              label="Cost Saved"
              value={`$${summary.total_cost_savings_usd.toLocaleString('en-US', { minimumFractionDigits: 2 })}`}
              sub="vs naive-default baseline"
            />
            <KpiCard
              label="CO₂e Saved"
              value={`${summary.total_carbon_savings_kg.toFixed(1)} kg`}
              sub="vs naive-default baseline"
            />
            <KpiCard
              label="Recommendations Issued"
              value={String(summary.recommendations_issued)}
            />
            <KpiCard
              label="Workloads"
              value={String(summary.total_workloads)}
            />
          </div>

          <section aria-labelledby="savings-chart-heading">
            <p id="savings-chart-heading" className="mb-3 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              Period savings summary
            </p>
            <div className="rounded-lg border border-line bg-bg-2 p-4">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={chartData} margin={{ top: 8, right: 16, left: 8, bottom: 8 }}>
                  <CartesianGrid horizontal vertical={false} stroke="var(--line)" />
                  <XAxis dataKey="name" tick={TICK_STYLE} axisLine={false} tickLine={false} />
                  <YAxis tick={TICK_STYLE} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={TOOLTIP_STYLE}
                    formatter={(v: number) => v.toLocaleString()}
                  />
                  <Bar dataKey="value" name="Amount" radius={0}>
                    {chartData.map((_entry, index) => (
                      <Cell key={`cell-${index}`} fill={index === 0 ? 'var(--ink-3)' : 'var(--accent)'} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section aria-labelledby="export-heading">
            <p id="export-heading" className="mb-3 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              Export audit report
            </p>
            <div className="flex gap-3">
              <ExportButton format="csv" from={appliedFrom} to={appliedTo} />
              <ExportButton format="pdf" from={appliedFrom} to={appliedTo} />
            </div>
            <p className="mt-2 font-mono text-[10px] text-ink-4">
              Exports include all workloads, recommendations, actuals, and variance data for the selected period.
              CDP, TCFD, and EU CSRD aligned.
            </p>
          </section>
        </>
      )}
    </div>
  )
}
