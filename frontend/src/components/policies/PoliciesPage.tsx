import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { get, post, put, del } from '@/lib/api'
import type { Policy, DryRunResult } from '@/types/api'
import PolicyEditor from './PolicyEditor'

interface DryRunPanelProps {
  result: DryRunResult
  onClose: () => void
}

function DryRunPanel({ result, onClose }: DryRunPanelProps) {
  return (
    <section
      aria-label="Dry-run results"
      className="mt-4 rounded border border-line-2 bg-bg-2 p-4"
    >
      <div className="mb-3 flex items-center justify-between">
        <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ dry-run · results ]
        </p>
        <button
          onClick={onClose}
          aria-label="Close dry-run results"
          className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 hover:text-ink-3 transition-colors duration-[120ms]"
        >
          close
        </button>
      </div>

      <div className="mb-4 flex gap-6">
        <span className="font-mono text-[12px]">
          <span className="text-ink-3">matched: </span>
          <span className="tabular-nums text-ink">{result.matched_workloads}</span>
        </span>
        <span className="font-mono text-[12px]">
          <span className="text-danger">blocked: </span>
          <span className="tabular-nums text-danger">{result.blocked_workloads}</span>
        </span>
        <span className="font-mono text-[12px]">
          <span className="text-warn">modified: </span>
          <span className="tabular-nums text-warn">{result.modified_workloads}</span>
        </span>
      </div>

      {result.sample_results.length > 0 && (
        <div className="overflow-x-auto rounded border border-line">
          <table className="w-full" aria-label="Dry-run samples">
            <thead>
              <tr className="border-b border-line">
                <th className="px-3 py-2 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Workload</th>
                <th className="px-3 py-2 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Action</th>
                <th className="px-3 py-2 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Reason</th>
              </tr>
            </thead>
            <tbody>
              {result.sample_results.map((s) => (
                <tr key={s.workload_id} className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
                  <td className="px-3 py-2 font-mono text-[13px] text-ink">{s.workload_id}</td>
                  <td className="px-3 py-2 font-mono text-[12px]" style={{
                    color: s.action === 'blocked' ? 'var(--danger)' : s.action === 'modified' ? 'var(--warn)' : 'var(--accent)'
                  }}>
                    {s.action}
                  </td>
                  <td className="px-3 py-2 font-mono text-[12px] text-ink-3">{s.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

export default function PoliciesPage() {
  const qc = useQueryClient()
  const [editorOpen, setEditorOpen] = useState(false)
  const [editTarget, setEditTarget] = useState<Policy | undefined>()
  const [dryRunPolicyId, setDryRunPolicyId] = useState<string | null>(null)
  const [dryRunResult, setDryRunResult] = useState<DryRunResult | null>(null)
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)

  const { data: policies, isLoading, isError } = useQuery<Policy[]>({
    queryKey: ['policies'],
    queryFn: () => get<Policy[]>('/api/v1/policies'),
  })

  const createMutation = useMutation({
    mutationFn: (data: { name: string; scope: string; yaml_content: string }) =>
      post<Policy>('/api/v1/policies', data),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['policies'] })
      setEditorOpen(false)
    },
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, data }: { id: string; data: { name: string; scope: string; yaml_content: string } }) =>
      put<Policy>(`/api/v1/policies/${id}`, data),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['policies'] })
      setEditorOpen(false)
      setEditTarget(undefined)
    },
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => del(`/api/v1/policies/${id}`),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['policies'] })
      setConfirmDeleteId(null)
    },
  })

  const dryRunMutation = useMutation({
    mutationFn: (id: string) => post<DryRunResult>(`/api/v1/policies/${id}/dry-run`, {}),
    onSuccess: (result, id) => {
      setDryRunPolicyId(id)
      setDryRunResult(result)
    },
  })

  function openCreate() {
    setEditTarget(undefined)
    setEditorOpen(true)
  }

  function openEdit(policy: Policy) {
    setEditTarget(policy)
    setEditorOpen(true)
  }

  function handleSave(data: { name: string; scope: string; yaml_content: string }) {
    if (editTarget) {
      updateMutation.mutate({ id: editTarget.id, data })
    } else {
      createMutation.mutate(data)
    }
  }

  const isSaving = createMutation.isPending || updateMutation.isPending

  return (
    <div className="space-y-4">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ policies ]</p>
      <div className="flex items-center justify-between">
        <p className="font-mono text-[12px] text-ink-3 max-w-prose">
          Declarative rules applied before the optimizer scores candidates. Hard limits block; soft preferences reweight.
        </p>
        <button
          onClick={openCreate}
          className="rounded-[6px] bg-accent btn-primary-glow px-3 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] focus-visible:outline-none"
        >
          + New Policy
        </button>
      </div>

      {isLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}
      {isError && (
        <p role="alert" className="font-mono text-[11px] text-danger">
          Failed to load policies.
        </p>
      )}

      {policies && policies.length === 0 && (
        <div className="rounded border border-dashed border-line px-8 py-12 text-center space-y-2">
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4">[ § no policies ]</p>
          <p className="font-serif text-[16px] font-light text-ink-3">No policies defined.</p>
          <p className="font-mono text-[11px] text-ink-4">Create one to start enforcing carbon and cost constraints.</p>
        </div>
      )}

      {policies && policies.length > 0 && (
        <div className="overflow-x-auto rounded border border-line">
          <table className="w-full" aria-label="Policies">
            <thead>
              <tr className="border-b border-line">
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Name</th>
                <th className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Scope</th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Last updated</th>
                <th className="px-4 py-3 text-right font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">Actions</th>
              </tr>
            </thead>
            <tbody>
              {policies.map((p) => (
                <tr key={p.id} className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
                  <td className="px-4 py-3 font-mono text-[13px] text-ink">{p.name}</td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">{p.scope}</td>
                  <td className="px-4 py-3 text-right font-mono text-[13px] tabular-nums text-ink-3">
                    {new Date(p.updated_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <button
                        onClick={() => openEdit(p)}
                        className="px-2 py-1 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3 hover:text-ink transition-colors duration-[120ms]"
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => dryRunMutation.mutate(p.id)}
                        disabled={dryRunMutation.isPending && dryRunMutation.variables === p.id}
                        className="px-2 py-1 font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3 hover:text-ink transition-colors duration-[120ms] disabled:opacity-50"
                      >
                        {dryRunMutation.isPending && dryRunMutation.variables === p.id ? 'Running…' : 'Dry Run'}
                      </button>
                      {confirmDeleteId === p.id ? (
                        <span className="flex items-center gap-1">
                          <button
                            onClick={() => deleteMutation.mutate(p.id)}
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
                          onClick={() => setConfirmDeleteId(p.id)}
                          className="px-2 py-1 font-mono text-[11px] uppercase tracking-[0.08em] text-danger/60 hover:text-danger transition-colors duration-[120ms]"
                        >
                          Delete
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {dryRunResult && dryRunPolicyId && (
        <DryRunPanel
          result={dryRunResult}
          onClose={() => {
            setDryRunResult(null)
            setDryRunPolicyId(null)
          }}
        />
      )}

      {editorOpen && (
        <PolicyEditor
          initial={editTarget}
          onSave={handleSave}
          onCancel={() => {
            setEditorOpen(false)
            setEditTarget(undefined)
          }}
          isSaving={isSaving}
        />
      )}
    </div>
  )
}
