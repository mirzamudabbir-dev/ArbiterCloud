import type { RecommendationOrDataRequest } from '@/types/api'
import FulcrumGlyph from '@/components/shared/FulcrumGlyph'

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
  const barColor = value >= 0.7 ? 'var(--accent)' : value >= 0.5 ? 'var(--warn)' : 'var(--danger)'
  return (
    <div className="flex items-center gap-2">
      <div
        className="h-1.5 flex-1 overflow-hidden rounded-full"
        style={{ backgroundColor: 'var(--line-2)' }}
      >
        <div
          className="h-full"
          style={{ width: `${pct}%`, backgroundColor: barColor }}
          aria-hidden="true"
        />
      </div>
      <span className="w-10 text-right font-mono text-[13px] tabular-nums text-ink">{fmtPct(value)}</span>
    </div>
  )
}

function RecommendationView({ rec }: { rec: Extract<RecommendationOrDataRequest, { type: 'recommendation' }> }) {
  const costSaved = rec.naive_default_baseline.predicted_cost_usd - rec.predicted_cost_usd
  const co2eSaved = rec.naive_default_baseline.predicted_co2e_kg - rec.predicted_co2e_kg
  const costPct = costSaved / rec.naive_default_baseline.predicted_cost_usd

  return (
    <div className="space-y-5">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          {
            label: 'Predicted cost',
            value: fmtUsd(rec.predicted_cost_usd),
            sub: `saves ${fmtUsd(costSaved)} (${fmtPct(costPct)})`,
            subAccent: true,
          },
          {
            label: 'Predicted CO₂e',
            value: `${rec.predicted_co2e_kg.toFixed(1)} kg`,
            sub: `saves ${co2eSaved.toFixed(1)} kg`,
            subAccent: true,
          },
          {
            label: 'Egress cost',
            value: fmtUsd(rec.predicted_egress_cost_usd),
          },
        ].map(({ label, value, sub, subAccent }) => (
          <div key={label} className="rounded border border-line bg-bg-3 p-3">
            <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">{label}</p>
            <p className="font-serif text-[18px] font-light tabular-nums text-ink leading-none">{value}</p>
            {sub && (
              <p className="mt-1 font-mono text-[10px]" style={{ color: subAccent ? 'var(--accent)' : 'var(--ink-3)' }}>
                {sub}
              </p>
            )}
          </div>
        ))}
        <div className="rounded border border-line bg-bg-3 p-3">
          <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Confidence</p>
          <div className="mt-3">
            <ConfidenceBar value={rec.confidence} />
          </div>
        </div>
      </div>

      <div className="rounded border border-line-2 border-l-2 bg-bg-3 p-4" style={{ borderLeftColor: 'var(--accent)' }}>
        <p className="mb-3 flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          <FulcrumGlyph size={16} />
          Recommended configuration
        </p>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-2 sm:grid-cols-4">
          {[
            { label: 'Hardware', value: rec.config.hardware_id },
            { label: 'Region', value: rec.config.region },
            { label: 'Precision', value: rec.config.precision },
            { label: 'Scheduled', value: rec.config.scheduled_at ?? 'Immediate' },
          ].map(({ label, value }) => (
            <div key={label}>
              <dt className="mb-0.5 font-mono text-[10px] uppercase tracking-[0.06em] text-ink-3">{label}</dt>
              <dd className="font-mono text-[13px] text-ink">{value}</dd>
            </div>
          ))}
        </dl>
      </div>

      <div className="rounded border border-line bg-bg-3 p-4">
        <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Explanation</p>
        <p className="font-mono text-[12px] text-ink-2">{rec.explanation}</p>
        {rec.config.profile_source === 'hardware_equivalence' && (
          <p className="mt-2 font-mono text-[11px] text-ink-3">
            Based on hardware specs and current pricing/carbon data — not a model-specific
            benchmark; confidence improves once classified.
          </p>
        )}
      </div>

      {rec.counterfactual_alternatives.length > 0 && (
        <div>
          <p className="mb-2 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Alternatives</p>
          <div className="overflow-x-auto rounded border border-line">
            <table className="w-full">
              <thead>
                <tr className="border-b border-line">
                  {['Rank', 'Hardware', 'Region', 'Precision', 'Cost', 'CO₂e', 'Confidence'].map((h) => (
                    <th key={h} className="px-3 py-2 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rec.counterfactual_alternatives.map((alt) => (
                  <tr key={alt.rank} className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
                    <td className="px-3 py-2 font-mono text-[13px] tabular-nums text-ink-3">#{alt.rank}</td>
                    <td className="px-3 py-2 font-mono text-[13px] text-ink">{alt.config.hardware_id}</td>
                    <td className="px-3 py-2 font-mono text-[13px] text-ink">{alt.config.region}</td>
                    <td className="px-3 py-2 font-mono text-[13px] text-ink">{alt.config.precision}</td>
                    <td className="px-3 py-2 font-mono text-[13px] tabular-nums text-ink">{fmtUsd(alt.predicted_cost_usd)}</td>
                    <td className="px-3 py-2 font-mono text-[13px] tabular-nums text-ink">{alt.predicted_co2e_kg.toFixed(1)} kg</td>
                    <td className="px-3 py-2 font-mono text-[13px] tabular-nums text-ink">{fmtPct(alt.confidence)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

function DataRequestView({ dr }: { dr: Extract<RecommendationOrDataRequest, { type: 'data_request' }> }) {
  return (
    <div className="rounded border border-warn/40 bg-warn/5 p-5">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 h-1.5 w-1.5 rounded-full flex-shrink-0" style={{ backgroundColor: 'var(--warn)' }} aria-hidden="true" />
        <div className="space-y-2">
          <p className="font-mono text-[12px]" style={{ color: 'var(--warn)' }}>
            Data request — recommendation blocked
          </p>
          <p className="font-mono text-[12px] text-ink-3">
            Reason: <span className="text-ink">{dr.reason}</span>
          </p>
          <p className="font-mono text-[12px] text-ink-3">
            Suggested action: <span className="text-ink">{dr.suggested_action}</span>
          </p>
          <p className="font-mono text-[11px] text-ink-4">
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
