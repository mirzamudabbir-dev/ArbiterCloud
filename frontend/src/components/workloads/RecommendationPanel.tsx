import type { RecommendationOrDataRequest } from '@/types/api'

export interface RecommendationPanelProps {
  data: RecommendationOrDataRequest
}

function fmtUsd(n: number): string {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 2 }).format(n)
}

function fmtPct(n: number): string {
  return `${(n * 100).toFixed(0)}%`
}

function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100)
  const color = value >= 0.7 ? 'bg-green-500' : value >= 0.5 ? 'bg-yellow-500' : 'bg-red-500'
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-gray-200 dark:bg-gray-700">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} aria-hidden="true" />
      </div>
      <span className="w-10 text-right text-sm tabular-nums">{fmtPct(value)}</span>
    </div>
  )
}

function RecommendationView({ rec }: { rec: Extract<RecommendationOrDataRequest, { type: 'recommendation' }> }) {
  const costSaved = rec.naive_default_baseline.estimated_cost_usd - rec.predicted_cost_usd
  const co2eSaved = rec.naive_default_baseline.estimated_co2e_kg - rec.predicted_co2e_kg
  const costPct = costSaved / rec.naive_default_baseline.estimated_cost_usd

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="rounded-lg border border-gray-200 p-4 dark:border-gray-700">
          <p className="text-xs text-gray-500 dark:text-gray-400">Predicted cost</p>
          <p className="mt-1 text-lg font-semibold tabular-nums">{fmtUsd(rec.predicted_cost_usd)}</p>
          <p className="text-xs text-green-600 dark:text-green-400">
            saves {fmtUsd(costSaved)} ({fmtPct(costPct)})
          </p>
        </div>
        <div className="rounded-lg border border-gray-200 p-4 dark:border-gray-700">
          <p className="text-xs text-gray-500 dark:text-gray-400">Predicted CO₂e</p>
          <p className="mt-1 text-lg font-semibold tabular-nums">{rec.predicted_co2e_kg.toFixed(1)} kg</p>
          <p className="text-xs text-green-600 dark:text-green-400">saves {co2eSaved.toFixed(1)} kg</p>
        </div>
        <div className="rounded-lg border border-gray-200 p-4 dark:border-gray-700">
          <p className="text-xs text-gray-500 dark:text-gray-400">Egress cost</p>
          <p className="mt-1 text-lg font-semibold tabular-nums">{fmtUsd(rec.predicted_egress_cost_usd)}</p>
        </div>
        <div className="rounded-lg border border-gray-200 p-4 dark:border-gray-700">
          <p className="text-xs text-gray-500 dark:text-gray-400">Confidence</p>
          <div className="mt-2">
            <ConfidenceBar value={rec.confidence} />
          </div>
        </div>
      </div>

      <div className="rounded-lg border border-gray-200 p-4 dark:border-gray-700">
        <h4 className="mb-3 text-sm font-medium text-gray-900 dark:text-gray-100">Recommended configuration</h4>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-2 text-sm sm:grid-cols-4">
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Hardware</dt>
            <dd className="font-mono">{rec.config.hardware_id}</dd>
          </div>
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Region</dt>
            <dd className="font-mono">{rec.config.region}</dd>
          </div>
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Precision</dt>
            <dd className="font-mono">{rec.config.precision}</dd>
          </div>
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Scheduled</dt>
            <dd>{rec.config.scheduled_at ?? 'Immediate'}</dd>
          </div>
        </dl>
      </div>

      <div className="rounded-lg bg-gray-50 p-4 text-sm text-gray-700 dark:bg-gray-800 dark:text-gray-300">
        <p className="font-medium text-gray-900 dark:text-gray-100">Explanation</p>
        <p className="mt-1">{rec.explanation}</p>
      </div>

      {rec.counterfactual_alternatives.length > 0 && (
        <div>
          <h4 className="mb-2 text-sm font-medium text-gray-900 dark:text-gray-100">Alternatives</h4>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-gray-200 text-left text-xs text-gray-500 dark:border-gray-700 dark:text-gray-400">
                <th className="pb-2 font-medium">Rank</th>
                <th className="pb-2 font-medium">Hardware</th>
                <th className="pb-2 font-medium">Region</th>
                <th className="pb-2 font-medium">Precision</th>
                <th className="pb-2 font-medium">Cost</th>
                <th className="pb-2 font-medium">CO₂e</th>
                <th className="pb-2 font-medium">Confidence</th>
              </tr>
            </thead>
            <tbody>
              {rec.counterfactual_alternatives.map((alt) => (
                <tr
                  key={alt.rank}
                  className="border-b border-gray-100 dark:border-gray-800"
                >
                  <td className="py-2 tabular-nums text-gray-500">#{alt.rank}</td>
                  <td className="py-2 font-mono">{alt.config.hardware_id}</td>
                  <td className="py-2 font-mono">{alt.config.region}</td>
                  <td className="py-2 font-mono">{alt.config.precision}</td>
                  <td className="py-2 tabular-nums">{fmtUsd(alt.predicted_cost_usd)}</td>
                  <td className="py-2 tabular-nums">{alt.predicted_co2e_kg.toFixed(1)} kg</td>
                  <td className="py-2 tabular-nums">{fmtPct(alt.confidence)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function DataRequestView({ dr }: { dr: Extract<RecommendationOrDataRequest, { type: 'data_request' }> }) {
  return (
    <div className="rounded-lg border border-yellow-300 bg-yellow-50 p-5 dark:border-yellow-700 dark:bg-yellow-950">
      <div className="flex items-start gap-3">
        <span className="mt-0.5 text-yellow-600 dark:text-yellow-400" aria-hidden="true">⚠</span>
        <div className="space-y-2">
          <p className="font-medium text-yellow-900 dark:text-yellow-100">Data request — recommendation blocked</p>
          <p className="text-sm text-yellow-800 dark:text-yellow-200">
            Reason: <span className="font-mono">{dr.reason}</span>
          </p>
          <p className="text-sm text-yellow-800 dark:text-yellow-200">
            Suggested action: <span className="font-mono">{dr.suggested_action}</span>
          </p>
          <p className="text-xs text-yellow-700 dark:text-yellow-300">
            Confidence was below the tenant threshold. Provide the requested telemetry to unblock the recommendation.
          </p>
        </div>
      </div>
    </div>
  )
}

export default function RecommendationPanel({ data }: RecommendationPanelProps) {
  if (data.type === 'recommendation') {
    return <RecommendationView rec={data} />
  }
  return <DataRequestView dr={data} />
}
