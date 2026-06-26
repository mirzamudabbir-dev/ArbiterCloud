import type { GroupRecommendation, GroupDataRequest } from '@/types/api'

export interface GroupRecommendationPanelProps {
  result: GroupRecommendation | GroupDataRequest
}

function MetricRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-line py-2.5 last:border-0">
      <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">{label}</span>
      <span className="font-mono text-[13px] tabular-nums text-ink">{value}</span>
    </div>
  )
}

function DataRequestPanel({ dr }: { dr: GroupDataRequest }) {
  const blockingMsg =
    dr.blocking_shard_index !== null
      ? `Shard ${dr.blocking_shard_index} is below the confidence threshold.`
      : null

  return (
    <div className="rounded border border-line bg-bg-2 p-4 space-y-3">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        [ data request ]
      </p>
      <div
        className="flex items-start gap-3 rounded border border-[var(--warn)] bg-[rgba(255,184,107,0.06)] p-3"
        role="alert"
      >
        <span
          className="mt-0.5 inline-block h-1.5 w-1.5 flex-shrink-0 rounded-full bg-[var(--warn)]"
          aria-hidden="true"
        />
        <div className="space-y-1">
          <p className="font-mono text-[11px] text-[var(--warn)]">{dr.reason.replace(/_/g, ' ')}</p>
          {blockingMsg && (
            <p className="font-mono text-[11px] text-ink-2">{blockingMsg}</p>
          )}
          <p className="font-mono text-[11px] text-ink-3">
            Suggested action:{' '}
            <span className="text-ink-2">{dr.suggested_action.replace(/_/g, ' ')}</span>
          </p>
        </div>
      </div>
    </div>
  )
}

function RecommendationPanel({ rec }: { rec: GroupRecommendation }) {
  const naive = rec.naive_default_baseline as Record<string, number>
  const naiveCost = naive['total_cost_usd'] ?? null
  const naiveCo2e = naive['total_co2e_kg'] ?? null
  const costSaved = naiveCost !== null ? Math.max(0, naiveCost - rec.predicted_total_cost_usd) : null
  const co2eSaved = naiveCo2e !== null ? Math.max(0, naiveCo2e - rec.predicted_total_co2e_kg) : null

  const alternatives = (
    rec.counterfactual_alternatives as { alternatives?: Array<Record<string, unknown>> }
  ).alternatives ?? []

  return (
    <div className="space-y-4">
      {/* Primary assignment */}
      <div className="rounded border border-line bg-bg-2 p-4 space-y-3">
        <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ joint recommendation · co-located ]
        </p>

        <div className="grid grid-cols-2 gap-x-8 gap-y-0">
          <MetricRow label="Hardware" value={rec.config.hardware_model} />
          <MetricRow label="Region" value={rec.config.region} />
          <MetricRow
            label="Total cost"
            value={`$${rec.predicted_total_cost_usd.toFixed(2)}`}
          />
          <MetricRow
            label="Total CO₂e"
            value={`${rec.predicted_total_co2e_kg.toFixed(3)} kg`}
          />
          <MetricRow
            label="Egress cost"
            value={`$${rec.predicted_total_egress_cost_usd.toFixed(2)}`}
          />
          <MetricRow
            label="Confidence"
            value={`${Math.round(rec.confidence * 100)}%`}
          />
        </div>

        {(costSaved !== null || co2eSaved !== null) && (
          <div className="mt-1 flex gap-6 border-t border-line pt-3">
            {costSaved !== null && (
              <div className="flex flex-col gap-0.5">
                <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4">
                  Cost saved
                </span>
                <span
                  className="font-mono text-[15px] tabular-nums"
                  style={{ color: 'var(--accent)' }}
                >
                  ${costSaved.toFixed(2)}
                </span>
              </div>
            )}
            {co2eSaved !== null && (
              <div className="flex flex-col gap-0.5">
                <span className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4">
                  CO₂e saved
                </span>
                <span
                  className="font-mono text-[15px] tabular-nums"
                  style={{ color: 'var(--accent)' }}
                >
                  {co2eSaved.toFixed(3)} kg
                </span>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Co-location note */}
      <div className="flex items-start gap-2 rounded border border-line px-3 py-2.5">
        <span
          className="mt-0.5 inline-block h-1.5 w-1.5 flex-shrink-0 rounded-full"
          style={{ backgroundColor: 'var(--accent)' }}
          aria-hidden="true"
        />
        <p className="font-mono text-[11px] text-ink-3">
          All shards are assigned to the same hardware and region (co-location enforced).
          Fast interconnect is guaranteed — no cross-region shard placement.
        </p>
      </div>

      {/* Explanation */}
      <p className="font-mono text-[11px] leading-relaxed text-ink-2">{rec.explanation}</p>

      {/* Alternatives */}
      {alternatives.length > 0 && (
        <div className="space-y-2">
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
            [ alternatives ]
          </p>
          <div className="divide-y divide-line rounded border border-line">
            {alternatives.map((alt, i) => (
              <div key={i} className="flex items-center justify-between gap-4 px-4 py-2.5">
                <span className="font-mono text-[11px] text-ink-3">
                  {String(alt['hardware_model'])} · {String(alt['region'])}
                </span>
                <div className="flex gap-4">
                  <span className="font-mono text-[11px] tabular-nums text-ink-2">
                    ${Number(alt['predicted_total_cost_usd']).toFixed(2)}
                  </span>
                  <span className="font-mono text-[11px] tabular-nums text-ink-3">
                    {Number(alt['predicted_total_co2e_kg']).toFixed(3)} kg
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export default function GroupRecommendationPanel({ result }: GroupRecommendationPanelProps) {
  if (result.type === 'group_data_request') {
    return <DataRequestPanel dr={result} />
  }
  return <RecommendationPanel rec={result} />
}
