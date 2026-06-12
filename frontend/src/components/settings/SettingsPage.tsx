import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { get, post, del } from '@/lib/api'
import type { ApiError } from '@/lib/api'
import { useTenant } from '@/hooks/useTenant'
import type {
  TenantMode,
  OperationalMode,
  ApiKey,
  ApiKeyCreated,
  ExternalAccountLink,
  Subscription,
  CheckoutSessionResponse,
  CancelSubscriptionResponse,
} from '@/types/api'
import ModePromotionModal from './ModePromotionModal'
import DisconnectRunPodModal from './DisconnectRunPodModal'

const MODE_ORDER: OperationalMode[] = ['shadow', 'advisory', 'gated', 'autonomous']

const MODE_DESCRIPTIONS: Record<OperationalMode, string> = {
  shadow:
    'Observes workloads, generates recommendations, takes no action. Shows hypothetical savings.',
  advisory:
    'Surfaces recommendations; user manually applies via UI, API, or CI.',
  gated:
    'Auto-applies within pre-approved policy classes; flags out-of-policy for human approval.',
  autonomous:
    'Fully automated within policy guardrails. Decision log only; alerts on anomalies.',
}

const MODE_DOT: Record<OperationalMode, string> = {
  shadow:     '#3d433f',
  advisory:   '#6b736d',
  gated:      '#ffb86b',
  autonomous: '#7cffb2',
}

function ModeLadder({
  current,
  onPromote,
  onDemote,
}: {
  current: OperationalMode
  onPromote: () => void
  onDemote: () => void
}) {
  const idx = MODE_ORDER.indexOf(current)
  const canPromote = idx < MODE_ORDER.length - 1
  const canDemote = idx > 0

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2 flex-wrap">
        {MODE_ORDER.map((m, i) => (
          <div key={m} className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1.5">
              <span
                className="inline-block h-1.5 w-1.5 rounded-full"
                style={{ backgroundColor: m === current ? MODE_DOT[m] : 'var(--ink-4)' }}
                aria-hidden="true"
              />
              <span
                className="font-mono text-[11px] uppercase tracking-[0.1em]"
                style={{ color: m === current ? MODE_DOT[m] : 'var(--ink-4)' }}
              >
                {m}
              </span>
            </span>
            {i < MODE_ORDER.length - 1 && (
              <span className="font-mono text-[10px] text-ink-4">→</span>
            )}
          </div>
        ))}
      </div>

      <div className="rounded border border-line bg-bg-3 p-4">
        <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          {current}
        </p>
        <p className="font-mono text-[12px] text-ink-2">{MODE_DESCRIPTIONS[current]}</p>
      </div>

      <div className="flex gap-3">
        {canPromote && (
          <button
            onClick={onPromote}
            className="rounded-[6px] bg-accent btn-primary-glow px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] focus-visible:outline-none"
          >
            Promote to {MODE_ORDER[idx + 1]} →
          </button>
        )}
        {canDemote && (
          <button
            onClick={onDemote}
            className="rounded-[2px] border border-line-2 px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink hover:border-line transition-colors duration-[180ms]"
          >
            ← Demote to {MODE_ORDER[idx - 1]}
          </button>
        )}
      </div>
    </div>
  )
}

function ApiKeysSection() {
  const qc = useQueryClient()
  const [creatingName, setCreatingName] = useState('')
  const [createOpen, setCreateOpen] = useState(false)
  const [newKeyValue, setNewKeyValue] = useState<string | null>(null)
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  const { data: keys, isLoading } = useQuery<ApiKey[]>({
    queryKey: ['api-keys'],
    queryFn: () => get<ApiKey[]>('/api/v1/auth/api-keys'),
  })

  const createMutation = useMutation({
    mutationFn: (name: string) => post<ApiKeyCreated>('/api/v1/auth/api-keys', { name }),
    onSuccess: (created) => {
      void qc.invalidateQueries({ queryKey: ['api-keys'] })
      setNewKeyValue(created.key)
      setCreatingName('')
      setCreateOpen(false)
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => del(`/api/v1/auth/api-keys/${id}`),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['api-keys'] })
      setConfirmDeleteId(null)
    },
  })

  function copyKey() {
    if (!newKeyValue) return
    void navigator.clipboard.writeText(newKeyValue).then(() => {
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    })
  }

  return (
    <section aria-labelledby="api-keys-heading" className="space-y-4">
      <div className="flex items-center justify-between">
        <p id="api-keys-heading" className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ api · keys ]
        </p>
        <button
          onClick={() => setCreateOpen(true)}
          className="rounded-[6px] bg-accent btn-primary-glow px-3 py-1.5 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms]"
        >
          + Create Key
        </button>
      </div>

      {newKeyValue && (
        <div
          role="alert"
          className="rounded border border-accent/40 bg-accent/5 p-4"
        >
          <p className="mb-2 font-mono text-[12px]" style={{ color: 'var(--accent)' }}>
            Copy your new API key now — it will not be shown again.
          </p>
          <div className="flex items-center gap-2">
            <code className="flex-1 overflow-x-auto rounded-[2px] border border-line bg-bg px-3 py-2 font-mono text-[12px] text-ink">
              {newKeyValue}
            </code>
            <button
              onClick={copyKey}
              className="shrink-0 rounded-[2px] border border-line-2 px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3 hover:text-ink hover:border-line transition-colors duration-[120ms]"
            >
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button
              onClick={() => setNewKeyValue(null)}
              className="shrink-0 font-mono text-[12px] text-ink-4 hover:text-ink-3 transition-colors duration-[120ms]"
              aria-label="Dismiss"
            >
              ✕
            </button>
          </div>
        </div>
      )}

      {createOpen && (
        <div className="flex items-center gap-3 rounded border border-line bg-bg-3 p-4">
          <input
            type="text"
            placeholder="Key name (e.g. CI Pipeline)"
            value={creatingName}
            onChange={(e) => setCreatingName(e.target.value)}
            autoFocus
            className="flex-1 h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]"
          />
          <button
            onClick={() => createMutation.mutate(creatingName)}
            disabled={!creatingName.trim() || createMutation.isPending}
            className="rounded-[6px] bg-accent btn-primary-glow px-3 py-1.5 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50"
          >
            {createMutation.isPending ? 'Creating…' : 'Create'}
          </button>
          <button
            onClick={() => { setCreateOpen(false); setCreatingName('') }}
            className="font-mono text-[12px] text-ink-4 hover:text-ink-3 transition-colors duration-[120ms]"
          >
            Cancel
          </button>
        </div>
      )}

      {isLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}

      {keys && keys.length > 0 && (
        <div className="overflow-x-auto rounded border border-line">
          <table className="w-full" aria-label="API keys">
            <thead>
              <tr className="border-b border-line">
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Name</th>
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Prefix</th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Created</th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Last used</th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {keys.map((k) => (
                <tr key={k.id} className="border-b border-line hover:bg-bg-2 transition-colors duration-[80ms]">
                  <td className="px-4 py-3 font-mono text-[13px] text-ink">{k.name}</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">{k.prefix}…</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                    {new Date(k.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                    {k.last_used_at ? new Date(k.last_used_at).toLocaleDateString() : '—'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {confirmDeleteId === k.id ? (
                      <span className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => deleteMutation.mutate(k.id)}
                          disabled={deleteMutation.isPending}
                          className="px-2 py-1 font-mono text-[11px] uppercase tracking-[0.08em] text-danger hover:bg-danger/[0.08] transition-colors duration-[120ms]"
                        >
                          Confirm
                        </button>
                        <button
                          onClick={() => setConfirmDeleteId(null)}
                          className="px-2 py-1 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-4 hover:text-ink-3 transition-colors duration-[120ms]"
                        >
                          Cancel
                        </button>
                      </span>
                    ) : (
                      <button
                        onClick={() => setConfirmDeleteId(k.id)}
                        className="px-2 py-1 font-mono text-[11px] uppercase tracking-[0.08em] text-danger/60 hover:text-danger transition-colors duration-[120ms]"
                      >
                        Revoke
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {keys && keys.length === 0 && !createOpen && (
        <p className="font-mono text-[11px] text-ink-4">No API keys. Create one to use the REST API or SDK.</p>
      )}
    </section>
  )
}

function ConnectedAccountsSection() {
  const qc = useQueryClient()
  const [confirmDisconnect, setConfirmDisconnect] = useState(false)

  const { data: link, error, isLoading } = useQuery<ExternalAccountLink, ApiError>({
    queryKey: ['runpod-link'],
    queryFn: () => get<ExternalAccountLink>('/api/v1/integrations/runpod'),
    retry: false,
  })

  const syncMutation = useMutation({
    mutationFn: () => post<void>('/api/v1/integrations/runpod/sync', {}),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['runpod-link'] })
    },
  })

  const disconnectMutation = useMutation({
    mutationFn: () => del('/api/v1/integrations/runpod'),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['runpod-link'] })
      setConfirmDisconnect(false)
    },
  })

  const notConnected = error?.status === 404

  return (
    <section aria-labelledby="connected-accounts-heading" className="space-y-4">
      <p id="connected-accounts-heading" className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        [ connected · accounts ]
      </p>

      {isLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}

      {notConnected && (
        <div className="space-y-3 rounded border border-line bg-bg-3 p-4">
          <p className="font-mono text-[12px] text-ink-2">
            Connect your RunPod account to sync pod usage for recommendations. We only request
            read-only access — Arbiter never starts, stops, or modifies your pods.
          </p>
          <Link
            to="/onboarding/connect-runpod"
            className="inline-flex rounded-[6px] bg-accent btn-primary-glow px-3 py-1.5 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms]"
          >
            Connect RunPod
          </Link>
        </div>
      )}

      {link && (
        <div className="space-y-3 rounded border border-line bg-bg-3 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="space-y-1">
              <p className="font-mono text-[12px] text-ink">
                RunPod — <span className="text-ink-2">{link.status}</span>
              </p>
              <p className="font-mono text-[11px] text-ink-3">
                {link.pod_count} pod{link.pod_count === 1 ? '' : 's'} ·{' '}
                {link.last_synced_at
                  ? `last synced ${new Date(link.last_synced_at).toLocaleString()}`
                  : 'not yet synced'}
              </p>
              {link.last_sync_error && (
                <p className="font-mono text-[11px] text-danger">{link.last_sync_error}</p>
              )}
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => syncMutation.mutate()}
                disabled={syncMutation.isPending}
                className="rounded-[2px] border border-line-2 px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3 hover:text-ink hover:border-line transition-colors duration-[120ms] disabled:opacity-50"
              >
                {syncMutation.isPending ? 'Syncing…' : 'Sync now'}
              </button>
              <button
                onClick={() => setConfirmDisconnect(true)}
                className="rounded-[2px] border border-danger/40 px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-danger hover:bg-danger/[0.08] transition-colors duration-[120ms]"
              >
                Disconnect
              </button>
            </div>
          </div>
        </div>
      )}

      {confirmDisconnect && (
        <DisconnectRunPodModal
          onConfirm={() => disconnectMutation.mutate()}
          onCancel={() => setConfirmDisconnect(false)}
          isPending={disconnectMutation.isPending}
        />
      )}
    </section>
  )
}

function BillingSection() {
  const qc = useQueryClient()
  const [confirmCancel, setConfirmCancel] = useState(false)

  const { data: subscription, isLoading } = useQuery<Subscription>({
    queryKey: ['subscription'],
    queryFn: () => get<Subscription>('/api/v1/billing/subscription'),
  })

  const checkoutMutation = useMutation({
    mutationFn: () => post<CheckoutSessionResponse>('/api/v1/billing/checkout-session', {}),
    onSuccess: (data) => {
      window.location.href = data.checkout_url
    },
  })

  const cancelMutation = useMutation({
    mutationFn: () => post<CancelSubscriptionResponse>('/api/v1/billing/cancel-subscription', {}),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['subscription'] })
      setConfirmCancel(false)
    },
  })

  return (
    <section aria-labelledby="billing-heading" className="space-y-4">
      <p id="billing-heading" className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        [ billing ]
      </p>

      {isLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}

      {subscription && (
        <div className="rounded border border-line bg-bg-3 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="space-y-1">
              <p className="font-mono text-[12px] text-ink">
                Plan — <span className="text-ink-2 uppercase">{subscription.plan}</span>
              </p>
              {subscription.status && (
                <p className="font-mono text-[11px] text-ink-3">
                  Status: {subscription.status}
                  {subscription.current_period_end &&
                    ` · renews ${new Date(subscription.current_period_end).toLocaleDateString()}`}
                </p>
              )}
            </div>

            {subscription.plan === 'free' && (
              <button
                onClick={() => checkoutMutation.mutate()}
                disabled={checkoutMutation.isPending}
                className="rounded-[6px] bg-accent btn-primary-glow px-3 py-1.5 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50"
              >
                {checkoutMutation.isPending ? 'Redirecting…' : 'Upgrade to Pro'}
              </button>
            )}

            {subscription.plan !== 'free' && confirmCancel && (
              <span className="flex items-center gap-2">
                <button
                  onClick={() => cancelMutation.mutate()}
                  disabled={cancelMutation.isPending}
                  className="rounded-[2px] border border-danger/40 px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-danger hover:bg-danger/[0.08] transition-colors duration-[120ms] disabled:opacity-50"
                >
                  {cancelMutation.isPending ? 'Cancelling…' : 'Confirm cancel'}
                </button>
                <button
                  onClick={() => setConfirmCancel(false)}
                  className="px-2 py-1 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-4 hover:text-ink-3 transition-colors duration-[120ms]"
                >
                  Cancel
                </button>
              </span>
            )}

            {subscription.plan !== 'free' && !confirmCancel && (
              <button
                onClick={() => setConfirmCancel(true)}
                className="rounded-[2px] border border-line-2 px-3 py-1.5 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3 hover:text-ink hover:border-line transition-colors duration-[120ms]"
              >
                Cancel subscription
              </button>
            )}
          </div>
        </div>
      )}
    </section>
  )
}

export default function SettingsPage() {
  const qc = useQueryClient()
  const [modalTarget, setModalTarget] = useState<OperationalMode | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const { data: tenant } = useTenant()

  const { data: modeData } = useQuery<TenantMode>({
    queryKey: ['tenant-mode'],
    queryFn: () => get<TenantMode>('/api/v1/tenants/me/mode'),
  })

  const currentMode: OperationalMode = modeData?.operational_mode ?? 'shadow'
  const currentIdx = MODE_ORDER.indexOf(currentMode)

  const modeMutation = useMutation({
    mutationFn: ({ mode, reason }: { mode: OperationalMode; reason: string }) =>
      post<TenantMode>('/api/v1/tenants/me/mode', { to_mode: mode, reason }),
    onSuccess: (data) => {
      void qc.invalidateQueries({ queryKey: ['tenant-mode'] })
      setModalTarget(null)
      setErrorMessage(null)
      setSuccessMessage(`Mode changed to ${data.operational_mode}.`)
      setTimeout(() => setSuccessMessage(null), 4000)
    },
    onError: (err: ApiError) => {
      setErrorMessage(err.detail ?? err.title ?? 'Mode change failed.')
    },
  })

  return (
    <div className="space-y-8">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ settings ]</p>
      {successMessage && (
        <div
          role="status"
          aria-live="polite"
          className="rounded border border-accent/40 bg-accent/5 px-4 py-3"
        >
          <p className="font-mono text-[12px]" style={{ color: 'var(--accent)' }}>{successMessage}</p>
        </div>
      )}
      {errorMessage && (
        <div
          role="alert"
          aria-live="assertive"
          className="rounded border border-danger/40 bg-danger/5 px-4 py-3"
        >
          <p className="font-mono text-[12px] text-danger">{errorMessage}</p>
        </div>
      )}

      <section aria-labelledby="mode-heading" className="space-y-4">
        <div>
          <p id="mode-heading" className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
            [ operational · mode ]
          </p>
          <p className="font-mono text-[12px] text-ink-3">
            All new tenants start in shadow mode. Promotion is explicit, audited, and reversible.
          </p>
        </div>

        <ModeLadder
          current={currentMode}
          onPromote={() => setModalTarget(MODE_ORDER[currentIdx + 1] ?? null)}
          onDemote={() => setModalTarget(MODE_ORDER[currentIdx - 1] ?? null)}
        />
      </section>

      <hr className="border-line" />

      <ApiKeysSection />

      <hr className="border-line" />

      <ConnectedAccountsSection />

      {tenant?.account_type === 'individual' && (
        <>
          <hr className="border-line" />
          <BillingSection />
        </>
      )}

      {modalTarget && (
        <ModePromotionModal
          currentMode={currentMode}
          targetMode={modalTarget}
          onConfirm={(reason) => modeMutation.mutate({ mode: modalTarget, reason })}
          onCancel={() => setModalTarget(null)}
          isPending={modeMutation.isPending}
        />
      )}
    </div>
  )
}
