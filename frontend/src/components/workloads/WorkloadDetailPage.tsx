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
  telemetry: 'Telemetry',
  model_estimate: 'Model estimate',
  similarity_estimate: 'Similarity estimate',
  fallback: 'Fallback default',
}

const SOURCE_STYLES: Record<WorkloadProfile['source'], string> = {
  telemetry: 'bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300',
  model_estimate: 'bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300',
  similarity_estimate: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900 dark:text-yellow-300',
  fallback: 'bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-300',
}

function ConfidenceBar({ value }: { value: number }) {
  const pct = Math.round(value * 100)
  const color = value >= 0.7 ? 'bg-green-500' : value >= 0.5 ? 'bg-yellow-500' : 'bg-red-500'
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-32 overflow-hidden rounded-full bg-gray-200 dark:bg-gray-700">
        <div className={`h-full rounded-full ${color}`} style={{ width: `${pct}%` }} aria-hidden="true" />
      </div>
      <span className="text-sm tabular-nums">{fmtPct(value)}</span>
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

  const showRec = workload?.status === 'recommendation_ready' || workload?.status === 'data_request'

  const { data: recData, isLoading: rLoading } = useQuery<RecommendationOrDataRequest>({
    queryKey: ['workloads', id, 'recommendation'],
    queryFn: () => get<RecommendationOrDataRequest>(`/api/v1/workloads/${id}/recommendation`),
    enabled: Boolean(id) && showRec,
  })

  if (wLoading) {
    return <p className="text-sm text-gray-500 dark:text-gray-400">Loading…</p>
  }

  if (wError || !workload) {
    return (
      <p role="alert" className="text-sm text-red-600 dark:text-red-400">
        Workload not found.
      </p>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-2 text-sm text-gray-500 dark:text-gray-400">
        <Link to="/workloads" className="hover:underline focus-visible:underline">
          Workloads
        </Link>
        <span>/</span>
        <span className="font-mono text-gray-700 dark:text-gray-300">{workload.id}</span>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">{workload.name}</h2>
        <StatusBadge value={workload.workload_class} variant="class" />
        <StatusBadge value={workload.status} variant="status" />
      </div>

      <section aria-labelledby="config-heading" className="rounded-lg border border-gray-200 p-5 dark:border-gray-700">
        <h3 id="config-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
          Submitted configuration
        </h3>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm sm:grid-cols-3">
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Framework</dt>
            <dd className="font-mono">{workload.framework}</dd>
          </div>
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Allowed regions</dt>
            <dd className="font-mono">{workload.allowed_regions.join(', ') || '—'}</dd>
          </div>
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Data location</dt>
            <dd className="font-mono truncate">{workload.data_location}</dd>
          </div>
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Data size</dt>
            <dd className="tabular-nums">{workload.data_size_gb} GB</dd>
          </div>
          <div>
            <dt className="text-gray-500 dark:text-gray-400">Submitted</dt>
            <dd className="tabular-nums">{new Date(workload.created_at).toLocaleString()}</dd>
          </div>
        </dl>
      </section>

      <section aria-labelledby="profile-heading" className="rounded-lg border border-gray-200 p-5 dark:border-gray-700">
        <h3 id="profile-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
          Profile
        </h3>
        {pLoading && <p className="text-sm text-gray-400">Loading profile…</p>}
        {profile && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
              <div>
                <p className="text-xs text-gray-500 dark:text-gray-400">Energy</p>
                <p className="mt-1 font-semibold tabular-nums">{profile.energy_kwh.toFixed(2)} kWh</p>
              </div>
              <div>
                <p className="text-xs text-gray-500 dark:text-gray-400">CO₂e</p>
                <p className="mt-1 font-semibold tabular-nums">{profile.co2e_kg.toFixed(2)} kg</p>
              </div>
              <div>
                <p className="text-xs text-gray-500 dark:text-gray-400">Estimated cost</p>
                <p className="mt-1 font-semibold tabular-nums">{fmtUsd(profile.cost_usd)}</p>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-4">
              <div>
                <p className="mb-1 text-xs text-gray-500 dark:text-gray-400">Confidence</p>
                <ConfidenceBar value={profile.confidence} />
              </div>
              <div>
                <p className="mb-1 text-xs text-gray-500 dark:text-gray-400">Source</p>
                <span
                  className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium ${SOURCE_STYLES[profile.source]}`}
                >
                  {SOURCE_LABELS[profile.source]}
                </span>
              </div>
            </div>
          </div>
        )}
      </section>

      {showRec && (
        <section aria-labelledby="optimizer-heading" className="rounded-lg border border-gray-200 p-5 dark:border-gray-700">
          <h3 id="optimizer-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
            Optimizer output
          </h3>
          {rLoading && <p className="text-sm text-gray-400">Loading recommendation…</p>}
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
