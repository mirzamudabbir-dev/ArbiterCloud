import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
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

interface KpiCardProps {
  label: string
  value: string
  sub?: string
}

function KpiCard({ label, value, sub }: KpiCardProps) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-5 dark:border-gray-700 dark:bg-gray-900">
      <p className="text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">{label}</p>
      <p className="mt-1 text-2xl font-bold tabular-nums text-gray-900 dark:text-gray-100">{value}</p>
      {sub && <p className="mt-0.5 text-xs text-gray-400">{sub}</p>}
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
        className="rounded-md border border-green-500 bg-green-50 px-4 py-2 text-sm font-medium text-green-700 hover:bg-green-100 dark:border-green-700 dark:bg-green-950 dark:text-green-300"
      >
        Download {format.toUpperCase()} ↓
      </a>
    )
  }

  if (jobId && job?.status !== 'completed') {
    return (
      <button
        disabled
        className="inline-flex items-center gap-2 rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-500 opacity-70"
      >
        <span
          aria-hidden="true"
          className="inline-block h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
        Generating {format.toUpperCase()}…
      </button>
    )
  }

  return (
    <button
      onClick={() => startExport.mutate()}
      disabled={startExport.isPending}
      className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 disabled:opacity-60 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-800"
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
        { name: 'Cost Saved', value: Number(summary.total_cost_saved_usd.toFixed(2)), fill: '#6366f1' },
        { name: 'CO₂e Saved (kg)', value: Number(summary.total_co2e_saved_kg.toFixed(1)), fill: '#10b981' },
      ]
    : []

  return (
    <div className="space-y-6">
      {/* Date range */}
      <div className="flex flex-wrap items-end gap-4">
        <div>
          <label htmlFor="report-from" className="mb-1 block text-xs font-medium text-gray-600 dark:text-gray-400">
            From
          </label>
          <input
            id="report-from"
            type="date"
            value={from}
            max={to}
            onChange={(e) => setFrom(e.target.value)}
            className="rounded-md border border-gray-300 px-3 py-1.5 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
          />
        </div>
        <div>
          <label htmlFor="report-to" className="mb-1 block text-xs font-medium text-gray-600 dark:text-gray-400">
            To
          </label>
          <input
            id="report-to"
            type="date"
            value={to}
            min={from}
            onChange={(e) => setTo(e.target.value)}
            className="rounded-md border border-gray-300 px-3 py-1.5 text-sm dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
          />
        </div>
        <button
          onClick={() => {
            setAppliedFrom(from)
            setAppliedTo(to)
          }}
          className="rounded-md bg-indigo-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Apply
        </button>
      </div>

      {isLoading && <p className="text-sm text-gray-400">Loading…</p>}
      {isError && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          Failed to load report data.
        </p>
      )}

      {summary && (
        <>
          {/* KPI cards */}
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
            <KpiCard
              label="Cost Saved"
              value={`$${summary.total_cost_saved_usd.toLocaleString('en-US', { minimumFractionDigits: 2 })}`}
              sub="vs naive-default baseline"
            />
            <KpiCard
              label="CO₂e Saved"
              value={`${summary.total_co2e_saved_kg.toFixed(1)} kg`}
              sub="vs naive-default baseline"
            />
            <KpiCard
              label="Recommendations Applied"
              value={String(summary.recommendations_applied)}
            />
            <KpiCard
              label="Workloads Processed"
              value={String(summary.workloads_processed)}
            />
          </div>

          {/* Chart */}
          <section aria-labelledby="savings-chart-heading">
            <h3
              id="savings-chart-heading"
              className="mb-3 text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Period savings summary
            </h3>
            <div className="rounded-lg border border-gray-200 bg-white p-4 dark:border-gray-700 dark:bg-gray-900">
              <ResponsiveContainer width="100%" height={240}>
                <BarChart data={chartData} margin={{ top: 8, right: 16, left: 8, bottom: 8 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                  <YAxis tick={{ fontSize: 12 }} />
                  <Tooltip formatter={(v: number) => v.toLocaleString()} />
                  <Legend />
                  <Bar dataKey="value" name="Amount" radius={[4, 4, 0, 0]}>
                    {chartData.map((entry) => (
                      <rect key={entry.name} fill={entry.fill} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          {/* Export */}
          <section aria-labelledby="export-heading">
            <h3
              id="export-heading"
              className="mb-3 text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Export audit report
            </h3>
            <div className="flex gap-3">
              <ExportButton format="csv" from={appliedFrom} to={appliedTo} />
              <ExportButton format="pdf" from={appliedFrom} to={appliedTo} />
            </div>
            <p className="mt-2 text-xs text-gray-400">
              Exports include all workloads, recommendations, actuals, and variance data for the selected period.
              CDP, TCFD, and EU CSRD aligned.
            </p>
          </section>
        </>
      )}
    </div>
  )
}
