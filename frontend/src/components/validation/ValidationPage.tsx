import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { VarianceByClass, VarianceByModel, VarianceHistogramBucket } from '@/types/api'
import VarianceHistogram from './VarianceHistogram'
import FulcrumGlyph from '@/components/shared/FulcrumGlyph'

function fmtPct(n: number): string {
  return `${(n * 100).toFixed(1)}%`
}

function VarianceCell({ value }: { value: number }) {
  const isHigh = value > 0.25
  return (
    <span
      className="font-mono text-[13px] tabular-nums"
      style={{ color: isHigh ? 'var(--danger)' : 'var(--ink)' }}
    >
      {fmtPct(value)}
    </span>
  )
}

export default function ValidationPage() {
  const { data: histogram, isLoading: hLoading } = useQuery<VarianceHistogramBucket[]>({
    queryKey: ['validation', 'histogram'],
    queryFn: () => get<VarianceHistogramBucket[]>('/api/v1/validation/histogram'),
  })

  const { data: byClass, isLoading: cLoading } = useQuery<VarianceByClass[]>({
    queryKey: ['validation', 'by-class'],
    queryFn: () => get<VarianceByClass[]>('/api/v1/validation/by-class'),
  })

  const { data: byModel, isLoading: mLoading } = useQuery<VarianceByModel[]>({
    queryKey: ['validation', 'by-model'],
    queryFn: () => get<VarianceByModel[]>('/api/v1/validation/by-model'),
  })

  return (
    <div className="space-y-8">
      <div>
        <p className="mb-2 flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          <FulcrumGlyph size={16} />
          30-day prediction accuracy
        </p>
        <p className="font-mono text-[12px] text-ink-3 max-w-prose">
          Distribution of (actual − predicted) / predicted across all completed runs.
          Zero variance is ideal; above 25% triggers automatic mode demotion.{' '}
          <a
            href="/docs/METHODOLOGY.md"
            target="_blank"
            rel="noreferrer"
            className="text-ink-2 underline hover:text-ink transition-colors duration-[120ms] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent"
            aria-label="Methodology documentation (opens in new tab)"
          >
            Methodology
          </a>
        </p>
      </div>

      <section aria-labelledby="histogram-heading">
        <h3 id="histogram-heading" className="mb-3 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          Variance distribution
        </h3>
        {hLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}
        {histogram && (
          <div className="rounded-lg border border-line bg-bg-2 p-4">
            <VarianceHistogram buckets={histogram} />
          </div>
        )}
      </section>

      <section aria-labelledby="by-class-heading">
        <h3 id="by-class-heading" className="mb-3 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          By workload class
        </h3>
        {cLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}
        {byClass && (
          <div className="overflow-x-auto rounded border border-line">
            <table className="w-full" aria-label="Variance by workload class">
              <thead>
                <tr className="border-b border-line">
                  <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Class</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">CO₂e variance (mean)</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Cost variance (mean)</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Records (7d)</th>
                </tr>
              </thead>
              <tbody>
                {byClass.map((row) => (
                  <tr key={row.workload_class} className="border-b border-line hover:bg-bg-2 transition-colors duration-[80ms]">
                    <td className="px-4 py-3 font-mono text-[13px] text-ink">{row.workload_class}</td>
                    <td className="px-4 py-3 text-right"><VarianceCell value={row.metrics.mean_co2e} /></td>
                    <td className="px-4 py-3 text-right"><VarianceCell value={row.metrics.mean_cost} /></td>
                    <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                      {row.metrics.record_count.toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section aria-labelledby="by-model-heading">
        <h3 id="by-model-heading" className="mb-3 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          By model
        </h3>
        {mLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}
        {byModel && (
          <div className="overflow-x-auto rounded border border-line">
            <table className="w-full" aria-label="Variance by model">
              <thead>
                <tr className="border-b border-line">
                  <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Model</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">CO₂e variance (mean)</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Cost variance (mean)</th>
                  <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Records (7d)</th>
                </tr>
              </thead>
              <tbody>
                {byModel.map((row) => (
                  <tr key={row.model_id} className="border-b border-line hover:bg-bg-2 transition-colors duration-[80ms]">
                    <td className="px-4 py-3 font-mono text-[13px] text-ink">{row.model_id}</td>
                    <td className="px-4 py-3 text-right"><VarianceCell value={row.metrics.mean_co2e} /></td>
                    <td className="px-4 py-3 text-right"><VarianceCell value={row.metrics.mean_cost} /></td>
                    <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                      {row.metrics.record_count.toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
