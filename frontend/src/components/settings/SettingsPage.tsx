import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { get, post, del } from '@/lib/api'
import type { TenantMode, OperationalMode, ApiKey, ApiKeyCreated } from '@/types/api'
import ModePromotionModal from './ModePromotionModal'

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

const MODE_COLORS: Record<OperationalMode, string> = {
  shadow: 'bg-gray-100 text-gray-700 dark:bg-gray-700 dark:text-gray-300',
  advisory: 'bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300',
  gated: 'bg-amber-100 text-amber-700 dark:bg-amber-900 dark:text-amber-300',
  autonomous: 'bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300',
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
            <div
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                m === current
                  ? MODE_COLORS[m] + ' ring-2 ring-indigo-500 ring-offset-1'
                  : 'bg-gray-100 text-gray-400 dark:bg-gray-800 dark:text-gray-600'
              }`}
            >
              {m}
            </div>
            {i < MODE_ORDER.length - 1 && (
              <span className="text-gray-300 dark:text-gray-600">→</span>
            )}
          </div>
        ))}
      </div>

      <div className="rounded-lg border border-gray-200 bg-gray-50 p-4 dark:border-gray-700 dark:bg-gray-800">
        <p className="text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400 mb-1">
          {current}
        </p>
        <p className="text-sm text-gray-700 dark:text-gray-300">{MODE_DESCRIPTIONS[current]}</p>
      </div>

      <div className="flex gap-3">
        {canPromote && (
          <button
            onClick={onPromote}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
          >
            Promote to {MODE_ORDER[idx + 1]} →
          </button>
        )}
        {canDemote && (
          <button
            onClick={onDemote}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-800"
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
        <h2 id="api-keys-heading" className="text-base font-semibold text-gray-900 dark:text-gray-100">
          API Keys
        </h2>
        <button
          onClick={() => setCreateOpen(true)}
          className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700"
        >
          + Create API Key
        </button>
      </div>

      {newKeyValue && (
        <div
          role="alert"
          className="rounded-lg border border-green-300 bg-green-50 p-4 dark:border-green-700 dark:bg-green-950"
        >
          <p className="mb-2 text-sm font-medium text-green-800 dark:text-green-200">
            Copy your new API key now — it will not be shown again.
          </p>
          <div className="flex items-center gap-2">
            <code className="flex-1 overflow-x-auto rounded bg-white px-3 py-2 text-xs font-mono text-gray-800 dark:bg-gray-800 dark:text-gray-200">
              {newKeyValue}
            </code>
            <button
              onClick={copyKey}
              className="shrink-0 rounded-md border border-green-400 px-3 py-1.5 text-xs font-medium text-green-700 hover:bg-green-100 dark:border-green-600 dark:text-green-300"
            >
              {copied ? 'Copied!' : 'Copy'}
            </button>
            <button
              onClick={() => setNewKeyValue(null)}
              className="shrink-0 text-xs text-gray-400 hover:text-gray-600"
              aria-label="Dismiss"
            >
              ✕
            </button>
          </div>
        </div>
      )}

      {createOpen && (
        <div className="flex items-center gap-3 rounded-lg border border-gray-200 bg-gray-50 p-4 dark:border-gray-700 dark:bg-gray-800">
          <input
            type="text"
            placeholder="Key name (e.g. CI Pipeline)"
            value={creatingName}
            onChange={(e) => setCreatingName(e.target.value)}
            autoFocus
            className="flex-1 rounded-md border border-gray-300 px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 dark:border-gray-600 dark:bg-gray-900 dark:text-gray-100"
          />
          <button
            onClick={() => createMutation.mutate(creatingName)}
            disabled={!creatingName.trim() || createMutation.isPending}
            className="rounded-md bg-indigo-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {createMutation.isPending ? 'Creating…' : 'Create'}
          </button>
          <button
            onClick={() => { setCreateOpen(false); setCreatingName('') }}
            className="text-sm text-gray-400 hover:text-gray-600"
          >
            Cancel
          </button>
        </div>
      )}

      {isLoading && <p className="text-sm text-gray-400">Loading…</p>}

      {keys && keys.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
          <table className="w-full text-sm" aria-label="API keys">
            <thead className="bg-gray-50 dark:bg-gray-800">
              <tr className="text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Prefix</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3">Last used</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
              {keys.map((k) => (
                <tr key={k.id} className="hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td className="px-4 py-3 font-medium text-gray-900 dark:text-gray-100">{k.name}</td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-500 dark:text-gray-400">{k.prefix}…</td>
                  <td className="px-4 py-3 tabular-nums text-gray-500 dark:text-gray-400">
                    {new Date(k.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 tabular-nums text-gray-500 dark:text-gray-400">
                    {k.last_used_at ? new Date(k.last_used_at).toLocaleDateString() : '—'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    {confirmDeleteId === k.id ? (
                      <span className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => deleteMutation.mutate(k.id)}
                          disabled={deleteMutation.isPending}
                          className="rounded px-2 py-1 text-xs font-semibold text-red-600 hover:bg-red-50"
                        >
                          Confirm
                        </button>
                        <button
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded px-2 py-1 text-xs text-gray-500 hover:bg-gray-100 dark:hover:bg-gray-700"
                        >
                          Cancel
                        </button>
                      </span>
                    ) : (
                      <button
                        onClick={() => setConfirmDeleteId(k.id)}
                        className="rounded px-2 py-1 text-xs font-medium text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950"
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
        <p className="text-sm text-gray-400">No API keys. Create one to use the REST API or SDK.</p>
      )}
    </section>
  )
}

export default function SettingsPage() {
  const qc = useQueryClient()
  const [modalTarget, setModalTarget] = useState<OperationalMode | null>(null)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  const { data: modeData } = useQuery<TenantMode>({
    queryKey: ['tenant-mode'],
    queryFn: () => get<TenantMode>('/api/v1/tenants/me/mode'),
  })

  const currentMode: OperationalMode = modeData?.mode ?? 'shadow'
  const currentIdx = MODE_ORDER.indexOf(currentMode)

  const modeMutation = useMutation({
    mutationFn: ({ mode, reason }: { mode: OperationalMode; reason: string }) =>
      post<TenantMode>('/api/v1/tenants/me/mode', { mode, reason }),
    onSuccess: (data) => {
      void qc.invalidateQueries({ queryKey: ['tenant-mode'] })
      setModalTarget(null)
      setSuccessMessage(`Mode changed to ${data.mode}.`)
      setTimeout(() => setSuccessMessage(null), 4000)
    },
  })

  return (
    <div className="space-y-8 max-w-3xl">
      {successMessage && (
        <div
          role="status"
          aria-live="polite"
          className="rounded-lg border border-green-300 bg-green-50 px-4 py-3 text-sm text-green-800 dark:border-green-700 dark:bg-green-950 dark:text-green-200"
        >
          {successMessage}
        </div>
      )}

      <section aria-labelledby="mode-heading" className="space-y-4">
        <div>
          <h2 id="mode-heading" className="text-base font-semibold text-gray-900 dark:text-gray-100">
            Operational Mode
          </h2>
          <p className="mt-1 text-sm text-gray-500 dark:text-gray-400">
            All new tenants start in shadow mode. Promotion is explicit, audited, and reversible.
          </p>
        </div>

        <ModeLadder
          current={currentMode}
          onPromote={() => setModalTarget(MODE_ORDER[currentIdx + 1] ?? null)}
          onDemote={() => setModalTarget(MODE_ORDER[currentIdx - 1] ?? null)}
        />
      </section>

      <hr className="border-gray-200 dark:border-gray-700" />

      <ApiKeysSection />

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
