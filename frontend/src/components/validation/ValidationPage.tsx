import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { VarianceByClass, VarianceByModel, VarianceHistogramBucket } from '@/types/api'
import VarianceHistogram from './VarianceHistogram'

function fmtPct(n: number): string {
  return `${(n * 100).toFixed(1)}%`
}

function VarianceCell({ value }: { value: number }) {
  const isHigh = value > 0.25
  return (
    <span className={isHigh ? 'font-semibold text-red-600 dark:text-red-400' : ''}>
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
        <h2 className="text-base font-semibold text-gray-900 dark:text-gray-100">
          30-Day Prediction Accuracy
        </h2>
        <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
          Distribution of (actual − predicted) / predicted across all completed runs.
          Zero variance is ideal; above 25% triggers automatic mode demotion.{' '}
          <a
            href="/docs/METHODOLOGY.md"
            target="_blank"
            rel="noreferrer"
            className="text-indigo-600 underline hover:text-indigo-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 dark:text-indigo-400"
            aria-label="Methodology documentation (opens in new tab)"
          >
            Methodology
          </a>
        </p>
      </div>

      <section aria-labelledby="histogram-heading">
        <h3 id="histogram-heading" className="mb-3 text-sm font-medium text-gray-700 dark:text-gray-300">
          Variance distribution
        </h3>
        {hLoading && <p className="text-sm text-gray-400">Loading…</p>}
        {histogram && <VarianceHistogram buckets={histogram} />}
      </section>

      <section aria-labelledby="by-class-heading">
        <h3 id="by-class-heading" className="mb-3 text-sm font-medium text-gray-700 dark:text-gray-300">
          By workload class
        </h3>
        {cLoading && <p className="text-sm text-gray-400">Loading…</p>}
        {byClass && (
          <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
            <table className="w-full text-sm" aria-label="Variance by workload class">
              <thead className="bg-gray-50 dark:bg-gray-800">
                <tr className="text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                  <th className="px-4 py-3">Class</th>
                  <th className="px-4 py-3">p50 variance</th>
                  <th className="px-4 py-3">p90 variance</th>
                  <th className="px-4 py-3">Samples (30d)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                {byClass.map((row) => (
                  <tr key={row.workload_class} className="hover:bg-gray-50 dark:hover:bg-gray-800/50">
                    <td className="px-4 py-3 font-mono text-gray-700 dark:text-gray-300">
                      {row.workload_class}
                    </td>
                    <td className="px-4 py-3 tabular-nums">
                      <VarianceCell value={row.variance_p50} />
                    </td>
                    <td className="px-4 py-3 tabular-nums">
                      <VarianceCell value={row.variance_p90} />
                    </td>
                    <td className="px-4 py-3 tabular-nums text-gray-500 dark:text-gray-400">
                      {row.sample_count.toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section aria-labelledby="by-model-heading">
        <h3 id="by-model-heading" className="mb-3 text-sm font-medium text-gray-700 dark:text-gray-300">
          By model
        </h3>
        {mLoading && <p className="text-sm text-gray-400">Loading…</p>}
        {byModel && (
          <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
            <table className="w-full text-sm" aria-label="Variance by model">
              <thead className="bg-gray-50 dark:bg-gray-800">
                <tr className="text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                  <th className="px-4 py-3">Model</th>
                  <th className="px-4 py-3">p50 variance</th>
                  <th className="px-4 py-3">p90 variance</th>
                  <th className="px-4 py-3">Samples (30d)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
                {byModel.map((row) => (
                  <tr key={row.model} className="hover:bg-gray-50 dark:hover:bg-gray-800/50">
                    <td className="px-4 py-3 font-mono text-gray-700 dark:text-gray-300">{row.model}</td>
                    <td className="px-4 py-3 tabular-nums">
                      <VarianceCell value={row.variance_p50} />
                    </td>
                    <td className="px-4 py-3 tabular-nums">
                      <VarianceCell value={row.variance_p90} />
                    </td>
                    <td className="px-4 py-3 tabular-nums text-gray-500 dark:text-gray-400">
                      {row.sample_count.toLocaleString()}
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
