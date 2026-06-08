import { Fragment, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { get, patch } from '@/lib/api'

interface TenantRow {
  id: string
  name: string
  plan: 'free' | 'pro' | 'enterprise' | string
  operational_mode: 'shadow' | 'advisory' | 'gated' | 'autonomous' | string
  user_count: number
  confidence_threshold: number
  created_at: string
  updated_at: string
}

const PLAN_COLOR: Record<string, string> = {
  free: '#6b736d',
  pro: '#b6bdb7',
  enterprise: '#7cffb2',
}

const MODE_DOT: Record<string, string> = {
  shadow: '#3d433f',
  advisory: '#6b736d',
  gated: '#ffb86b',
  autonomous: '#7cffb2',
}

const MODE_TEXT: Record<string, string> = {
  shadow: '#6b736d',
  advisory: '#6b736d',
  gated: '#ffb86b',
  autonomous: '#7cffb2',
}

const MODES = ['shadow', 'advisory', 'gated', 'autonomous']
const PLANS = ['free', 'pro', 'enterprise']

interface ModeModalState {
  tenant: TenantRow
  targetMode: string
}

interface PlanModalState {
  tenant: TenantRow
  targetPlan: string
}

export default function TenantsPage() {
  const qc = useQueryClient()
  const [expanded, setExpanded] = useState<string | null>(null)
  const [modal, setModal] = useState<ModeModalState | null>(null)
  const [reason, setReason] = useState('')
  const [planModal, setPlanModal] = useState<PlanModalState | null>(null)

  const { data: tenants = [], isLoading } = useQuery({
    queryKey: ['admin', 'tenants'],
    queryFn: () => get<TenantRow[]>('/api/v1/admin/tenants?limit=200'),
  })

  const modeMutation = useMutation({
    mutationFn: ({ id, mode, reason }: { id: string; mode: string; reason: string }) =>
      patch<TenantRow>(`/api/v1/admin/tenants/${id}/mode`, { mode, reason }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['admin', 'tenants'] })
      setModal(null)
      setReason('')
    },
  })

  const planMutation = useMutation({
    mutationFn: ({ id, plan }: { id: string; plan: string }) =>
      patch<TenantRow>(`/api/v1/admin/tenants/${id}/plan`, { plan }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['admin', 'tenants'] })
      setPlanModal(null)
    },
  })

  function openModal(tenant: TenantRow, targetMode: string) {
    setModal({ tenant, targetMode })
    setReason('')
  }

  function confirmMode() {
    if (!modal || !reason.trim()) return
    modeMutation.mutate({ id: modal.tenant.id, mode: modal.targetMode, reason: reason.trim() })
  }

  function confirmPlan() {
    if (!planModal) return
    planMutation.mutate({ id: planModal.tenant.id, plan: planModal.targetPlan })
  }

  return (
    <div className="space-y-5 max-w-6xl">
      <h1 className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        [ admin · tenants ]
      </h1>

      <div className="rounded-[4px] border border-line overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-line">
              {['Name', 'Plan', 'Mode', 'Users', 'Confidence', 'Created', 'Actions'].map((h) => (
                <th key={h} className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">loading…</td>
              </tr>
            ) : !tenants.length ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">No tenants.</td>
              </tr>
            ) : (
              tenants.map((tenant) => (
                <Fragment key={tenant.id}>
                  <tr
                    className="border-b border-line hover:bg-bg-2 transition-colors duration-[80ms] cursor-pointer"
                    onClick={() => setExpanded(expanded === tenant.id ? null : tenant.id)}
                  >
                    <td className="px-4 py-3 font-mono text-[13px] text-ink">{tenant.name}</td>
                    <td className="px-4 py-3">
                      <span
                        className="font-mono text-[9px] uppercase tracking-[0.22em] rounded-[3px] border px-1.5 py-0.5"
                        style={{
                          color: PLAN_COLOR[tenant.plan] ?? '#6b736d',
                          borderColor: PLAN_COLOR[tenant.plan] ?? '#1f2622',
                        }}
                      >
                        {tenant.plan}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="inline-flex items-center gap-1.5">
                        <span
                          className="inline-block h-1 w-1 rounded-full flex-shrink-0"
                          style={{ backgroundColor: MODE_DOT[tenant.operational_mode] ?? '#6b736d' }}
                          aria-hidden="true"
                        />
                        <span
                          className="font-mono text-[11px]"
                          style={{ color: MODE_TEXT[tenant.operational_mode] ?? '#6b736d' }}
                        >
                          {tenant.operational_mode}
                        </span>
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-[13px] text-ink">
                      {tenant.user_count}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-[13px] text-ink">
                      {tenant.confidence_threshold.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                      {new Date(tenant.created_at).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 flex gap-3" onClick={(e) => e.stopPropagation()}>
                      <button
                        onClick={() => {
                          const next = MODES[(MODES.indexOf(tenant.operational_mode) + 1) % MODES.length]
                          if (next) openModal(tenant, next)
                        }}
                        className="font-mono text-[11px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink transition-colors duration-[120ms] px-2 py-1"
                      >
                        Change mode
                      </button>
                      <button
                        onClick={() => {
                          const next = PLANS[(PLANS.indexOf(tenant.plan) + 1) % PLANS.length]
                          if (next) setPlanModal({ tenant, targetPlan: next })
                        }}
                        className="font-mono text-[11px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink transition-colors duration-[120ms] px-2 py-1"
                      >
                        Change plan
                      </button>
                    </td>
                  </tr>
                  {expanded === tenant.id && (
                    <tr className="border-b border-line bg-bg-3">
                      <td colSpan={7} className="px-6 py-4">
                        <div className="grid grid-cols-3 gap-6">
                          <div>
                            <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 mb-1">Tenant ID</p>
                            <p className="font-mono text-[12px] text-ink-2">{tenant.id}</p>
                          </div>
                          <div>
                            <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 mb-1">Plan</p>
                            <p className="font-mono text-[12px] text-ink-2">{tenant.plan}</p>
                          </div>
                          <div>
                            <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 mb-1">Mode</p>
                            <p className="font-mono text-[12px] text-ink-2">{tenant.operational_mode}</p>
                          </div>
                          <div>
                            <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 mb-1">Confidence threshold</p>
                            <p className="font-mono text-[12px] text-ink-2">{tenant.confidence_threshold}</p>
                          </div>
                          <div>
                            <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 mb-1">Users</p>
                            <p className="font-mono text-[12px] text-ink-2">{tenant.user_count}</p>
                          </div>
                          <div>
                            <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 mb-1">Last updated</p>
                            <p className="font-mono text-[12px] text-ink-2">{new Date(tenant.updated_at).toLocaleString()}</p>
                          </div>
                        </div>
                        <div className="mt-4 flex gap-2 flex-wrap">
                          <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 self-center mr-1">Mode:</span>
                          {MODES.filter((m) => m !== tenant.operational_mode).map((m) => (
                            <button
                              key={m}
                              onClick={() => openModal(tenant, m)}
                              className="font-mono text-[11px] uppercase tracking-[0.04em] border border-line-2 text-ink-3 hover:text-ink hover:border-ink-3 px-3 py-1.5 rounded-[2px] transition-colors duration-[120ms]"
                            >
                              → {m}
                            </button>
                          ))}
                        </div>
                        <div className="mt-2 flex gap-2 flex-wrap">
                          <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 self-center mr-1">Plan:</span>
                          {PLANS.filter((p) => p !== tenant.plan).map((p) => (
                            <button
                              key={p}
                              onClick={() => setPlanModal({ tenant, targetPlan: p })}
                              className="font-mono text-[11px] uppercase tracking-[0.04em] border border-line-2 text-ink-3 hover:text-ink hover:border-ink-3 px-3 py-1.5 rounded-[2px] transition-colors duration-[120ms]"
                              style={{ borderColor: PLAN_COLOR[p] ?? undefined, color: PLAN_COLOR[p] ?? undefined }}
                            >
                              → {p}
                            </button>
                          ))}
                        </div>
                      </td>
                    </tr>
                  )}
                </Fragment>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Plan change modal */}
      {planModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-bg/80"
          onClick={() => setPlanModal(null)}
        >
          <div
            className="w-full max-w-sm rounded-[8px] border border-line-2 bg-bg-2 p-6 space-y-5"
            onClick={(e) => e.stopPropagation()}
          >
            <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              [ plan · change ]
            </p>
            <div className="space-y-2">
              <div className="flex items-center gap-3">
                <span className="font-mono text-[11px] text-ink-3">
                  {planModal.tenant.plan}
                </span>
                <span className="font-mono text-[11px] text-ink-4">→</span>
                <span
                  className="font-mono text-[11px]"
                  style={{ color: PLAN_COLOR[planModal.targetPlan] ?? '#e8eee9' }}
                >
                  {planModal.targetPlan}
                </span>
              </div>
              <p className="font-mono text-[11px] text-ink-4">
                Tenant: {planModal.tenant.name}
              </p>
              <p className="font-mono text-[11px] text-warn">
                All users on this tenant will be notified by email.
              </p>
            </div>
            <div className="flex gap-3 justify-end">
              <button
                onClick={() => setPlanModal(null)}
                className="font-mono text-[11px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink px-3 py-1.5 transition-colors duration-[120ms]"
              >
                Cancel
              </button>
              <button
                onClick={confirmPlan}
                disabled={planMutation.isPending}
                className="font-mono text-[11px] uppercase tracking-[0.04em] border border-warn text-warn hover:bg-warn/[0.08] px-4 py-1.5 rounded-[2px] transition-colors duration-[120ms] disabled:opacity-40"
              >
                {planMutation.isPending ? 'Saving…' : 'Confirm change'}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Mode change modal */}
      {modal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-bg/80"
          onClick={() => { setModal(null); setReason('') }}
        >
          <div
            className="w-full max-w-sm rounded-[8px] border border-line-2 bg-bg-2 p-6 space-y-5"
            onClick={(e) => e.stopPropagation()}
          >
            <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              [ mode · change ]
            </p>
            <div className="space-y-2">
              <div className="flex items-center gap-3">
                <span className="font-mono text-[11px] text-ink-3">
                  {modal.tenant.operational_mode}
                </span>
                <span className="font-mono text-[11px] text-ink-4">→</span>
                <span className="font-mono text-[11px]" style={{ color: MODE_TEXT[modal.targetMode] ?? '#e8eee9' }}>
                  {modal.targetMode}
                </span>
              </div>
              <p className="font-mono text-[11px] text-ink-4">
                Tenant: {modal.tenant.name}
              </p>
              <p className="font-mono text-[11px] text-warn">
                This action is audited and logged with your user ID.
              </p>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="mode-reason" className="block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3">
                Reason (required)
              </label>
              <input
                id="mode-reason"
                type="text"
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="e.g. customer passed 30-day shadow review"
                className="w-full h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]"
              />
            </div>
            <div className="flex gap-3 justify-end">
              <button
                onClick={() => { setModal(null); setReason('') }}
                className="font-mono text-[11px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink px-3 py-1.5 transition-colors duration-[120ms]"
              >
                Cancel
              </button>
              <button
                onClick={confirmMode}
                disabled={!reason.trim() || modeMutation.isPending}
                className="font-mono text-[11px] uppercase tracking-[0.04em] border border-warn text-warn hover:bg-warn/[0.08] px-4 py-1.5 rounded-[2px] transition-colors duration-[120ms] disabled:opacity-40"
              >
                {modeMutation.isPending ? 'Saving…' : 'Confirm change'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
