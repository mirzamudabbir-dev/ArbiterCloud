import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { Workload, WorkloadProfile, RecommendationOrDataRequest } from '@/types/api'
import StatusBadge from '@/components/shared/StatusBadge'
import RecommendationPanel from './RecommendationPanel'
import RoutingDecisionPanel from '@/routes/workloads/RoutingDecisionPanel'

function fmtUsd(n: number): string {
  return new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', minimumFractionDigits: 2 }).format(n)
}

function fmtPct(n: number): string {
  return `${(n * 100).toFixed(0)}%`
}

const SOURCE_LABELS: Record<WorkloadProfile['source'], string> = {
  telemetry:           'Telemetry',
  model_estimate:      'Model estimate',
  similarity_estimate: 'Similarity estimate',
  fallback:            'Fallback default',
  calibration:         'Calibration',
  hardware_equivalence: 'Hardware equivalence',
}

const SOURCE_DOT: Record<WorkloadProfile['source'], string> = {
  telemetry:           'var(--accent)',
  model_estimate:      'var(--ink-3)',
  similarity_estimate: 'var(--warn)',
  fallback:            'var(--danger)',
  calibration:         'var(--ink-3)',
  hardware_equivalence: 'var(--warn)',
}

function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100)
  const barColor = value >= 0.7 ? 'var(--accent)' : value >= 0.5 ? 'var(--warn)' : 'var(--danger)'
  return (
    <div className="flex items-center gap-2">
      <div
        className="h-1.5 w-32 overflow-hidden rounded-full"
        style={{ backgroundColor: 'var(--line-2)' }}
        role="meter"
        aria-valuenow={pct}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <div
          className="h-full"
          style={{ width: `${pct}%`, backgroundColor: barColor }}
          aria-hidden="true"
        />
      </div>
      <span className="font-mono text-[13px] tabular-nums text-ink">{fmtPct(value)}</span>
    </div>
  )
}

export default function WorkloadDetailPage() {
  const { id } = useParams<{ id: string }>()

  const { data: workload, isLoading: wLoading, isError: wError } = useQuery<Workload>({
    queryKey: ['workloads', id],
    queryFn: () => get<Workload>(`/api/v1/workloads/${id}`),
    enabled: Boolean(id),
  })

  const { data: profile, isLoading: pLoading } = useQuery<WorkloadProfile>({
    queryKey: ['workloads', id, 'profile'],
    queryFn: () => get<WorkloadProfile>(`/api/v1/workloads/${id}/profile`),
    enabled: Boolean(id),
  })

  const showRec = workload?.status === 'recommendation_ready' || workload?.status === 'data_requested'

  const { data: recData, isLoading: rLoading } = useQuery<RecommendationOrDataRequest>({
    queryKey: ['workloads', id, 'recommendation'],
    queryFn: () => get<RecommendationOrDataRequest>(`/api/v1/workloads/${id}/recommendation`),
    enabled: Boolean(id) && showRec,
  })

  if (wLoading) {
    return <p className="font-mono text-[11px] text-ink-4">Loading…</p>
  }

  if (wError || !workload) {
    return (
      <p role="alert" className="font-mono text-[11px] text-danger">
        Workload not found.
      </p>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-1.5 font-mono text-[11px] text-ink-3">
        <Link to="/workloads" className="hover:text-ink transition-colors duration-[120ms] focus-visible:underline">
          workloads
        </Link>
        <span className="text-ink-4">/</span>
        <span className="text-ink">{workload.id}</span>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <h2 className="font-mono text-[16px] text-ink">{workload.name}</h2>
        <StatusBadge value={workload.workload_class} variant="class" />
        <StatusBadge value={workload.status} variant="status" />
      </div>

      <section aria-labelledby="config-heading" className="rounded-lg border border-line bg-bg-2 p-5">
        <p id="config-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ config · submitted ]
        </p>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 sm:grid-cols-3">
          <div>
            <dt className="mb-0.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Framework</dt>
            <dd className="font-mono text-[13px] text-ink">{workload.framework}</dd>
          </div>
          <div>
            <dt className="mb-0.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Allowed regions</dt>
            <dd className="font-mono text-[13px] text-ink">{workload.allowed_regions.join(', ') || '—'}</dd>
          </div>
          <div>
            <dt className="mb-0.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Data location</dt>
            <dd className="font-mono text-[13px] text-ink truncate">{workload.data_location}</dd>
          </div>
          <div>
            <dt className="mb-0.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Data size</dt>
            <dd className="font-mono text-[13px] tabular-nums text-ink">{workload.data_size_gb} GB</dd>
          </div>
          <div>
            <dt className="mb-0.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Submitted</dt>
            <dd className="font-mono text-[13px] tabular-nums text-ink">{new Date(workload.created_at).toLocaleString()}</dd>
          </div>
        </dl>
      </section>

      <section aria-labelledby="profile-heading" className="rounded-lg border border-line bg-bg-2 p-5">
        <p id="profile-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ profile · energy / cost / carbon ]
        </p>
        {pLoading && <p className="font-mono text-[11px] text-ink-4">Loading profile…</p>}
        {profile && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <div>
                <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Energy</p>
                <p className="font-serif text-[22px] font-light tabular-nums text-ink leading-none">{profile.energy_kwh.toFixed(2)} kWh</p>
              </div>
              <div>
                <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">CO₂e</p>
                <p className="font-serif text-[22px] font-light tabular-nums text-ink leading-none">{profile.co2e_kg.toFixed(2)} kg</p>
              </div>
              <div>
                <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Estimated cost</p>
                <p className="font-serif text-[22px] font-light tabular-nums text-ink leading-none">{fmtUsd(profile.cost_usd)}</p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-6">
              <div>
                <p className="mb-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Confidence</p>
                <ConfidenceBar value={profile.confidence} />
              </div>
              <div>
                <p className="mb-1.5 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Source</p>
                <span className="inline-flex items-center gap-1.5">
                  <span
                    className="inline-block h-1 w-1 rounded-full"
                    style={{ backgroundColor: SOURCE_DOT[profile.source] }}
                    aria-hidden="true"
                  />
                  <span className="font-mono text-[11px] text-ink-3">{SOURCE_LABELS[profile.source]}</span>
                </span>
              </div>
            </div>
          </div>
        )}
      </section>

      {showRec && (
        <section aria-labelledby="optimizer-heading" className="rounded-lg border border-line bg-bg-2 p-5">
          <p id="optimizer-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
            [ optimizer · output ]
          </p>
          {rLoading && <p className="font-mono text-[11px] text-ink-4">Loading recommendation…</p>}
          {recData && <RecommendationPanel data={recData} />}
        </section>
      )}

      <RoutingDecisionPanel
        workloadId={workload.id}
        workloadStatus={workload.status}
        recommendationConfig={recData?.type === 'recommendation' ? recData.config : undefined}
      />
    </div>
  )
}
