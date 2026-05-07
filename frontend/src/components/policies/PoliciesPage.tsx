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
      className="mt-4 rounded-lg border border-indigo-200 bg-indigo-50 p-4 dark:border-indigo-800 dark:bg-indigo-950/40"
    >
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-indigo-900 dark:text-indigo-200">Dry-run results</h3>
        <button
          onClick={onClose}
          aria-label="Close dry-run results"
          className="text-xs text-indigo-600 hover:underline dark:text-indigo-400"
        >
          Close
        </button>
      </div>

      <div className="mb-4 flex gap-6 text-sm">
        <span>
          <strong className="text-gray-900 dark:text-gray-100">Matched:</strong>{' '}
          <span className="tabular-nums">{result.matched_workloads}</span>
        </span>
        <span>
          <strong className="text-red-700 dark:text-red-400">Blocked:</strong>{' '}
          <span className="tabular-nums text-red-700 dark:text-red-400">{result.blocked_workloads}</span>
        </span>
        <span>
          <strong className="text-amber-700 dark:text-amber-400">Modified:</strong>{' '}
          <span className="tabular-nums text-amber-700 dark:text-amber-400">{result.modified_workloads}</span>
        </span>
      </div>

      {result.sample_results.length > 0 && (
        <div className="overflow-x-auto rounded border border-indigo-200 dark:border-indigo-700">
          <table className="w-full text-xs" aria-label="Dry-run samples">
            <thead className="bg-indigo-100 dark:bg-indigo-900/50">
              <tr className="text-left font-medium uppercase tracking-wider text-indigo-700 dark:text-indigo-300">
                <th className="px-3 py-2">Workload</th>
                <th className="px-3 py-2">Action</th>
                <th className="px-3 py-2">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-indigo-100 dark:divide-indigo-800">
              {result.sample_results.map((s) => (
                <tr key={s.workload_id}>
                  <td className="px-3 py-2 font-mono text-gray-700 dark:text-gray-300">{s.workload_id}</td>
                  <td className="px-3 py-2">
                    <span
                      className={
                        s.action === 'blocked'
                          ? 'font-semibold text-red-600 dark:text-red-400'
                          : s.action === 'modified'
                            ? 'font-semibold text-amber-600 dark:text-amber-400'
                            : 'text-green-600 dark:text-green-400'
                      }
                    >
                      {s.action}
                    </span>
                  </td>
                  <td className="px-3 py-2 text-gray-600 dark:text-gray-400">{s.reason}</td>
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
      <div className="flex items-center justify-between">
        <p className="text-sm text-gray-500 dark:text-gray-400">
          Declarative rules applied before the optimizer scores candidates. Hard limits block; soft preferences reweight.
        </p>
        <button
          onClick={openCreate}
          className="rounded-md bg-indigo-600 px-3 py-2 text-sm font-medium text-white hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
        >
          + New Policy
        </button>
      </div>

      {isLoading && <p className="text-sm text-gray-400">Loading…</p>}
      {isError && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          Failed to load policies.
        </p>
      )}

      {policies && policies.length === 0 && (
        <div className="rounded-lg border border-gray-200 px-6 py-10 text-center text-sm text-gray-400 dark:border-gray-700">
          No policies yet. Create one to start enforcing carbon and cost constraints.
        </div>
      )}

      {policies && policies.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-gray-200 dark:border-gray-700">
          <table className="w-full text-sm" aria-label="Policies">
            <thead className="bg-gray-50 dark:bg-gray-800">
              <tr className="text-left text-xs font-medium uppercase tracking-wider text-gray-500 dark:text-gray-400">
                <th className="px-4 py-3">Name</th>
                <th className="px-4 py-3">Scope</th>
                <th className="px-4 py-3">Last updated</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-100 dark:divide-gray-800">
              {policies.map((p) => (
                <tr key={p.id} className="hover:bg-gray-50 dark:hover:bg-gray-800/50">
                  <td className="px-4 py-3 font-medium text-gray-900 dark:text-gray-100">{p.name}</td>
                  <td className="px-4 py-3 font-mono text-xs text-gray-500 dark:text-gray-400">{p.scope}</td>
                  <td className="px-4 py-3 tabular-nums text-gray-500 dark:text-gray-400">
                    {new Date(p.updated_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <div className="flex items-center justify-end gap-2">
                      <button
                        onClick={() => openEdit(p)}
                        className="rounded px-2 py-1 text-xs font-medium text-indigo-600 hover:bg-indigo-50 dark:text-indigo-400 dark:hover:bg-indigo-950"
                      >
                        Edit
                      </button>
                      <button
                        onClick={() => dryRunMutation.mutate(p.id)}
                        disabled={dryRunMutation.isPending && dryRunMutation.variables === p.id}
                        className="rounded px-2 py-1 text-xs font-medium text-violet-600 hover:bg-violet-50 disabled:opacity-60 dark:text-violet-400 dark:hover:bg-violet-950"
                      >
                        {dryRunMutation.isPending && dryRunMutation.variables === p.id ? 'Running…' : 'Dry Run'}
                      </button>
                      {confirmDeleteId === p.id ? (
                        <span className="flex items-center gap-1">
                          <button
                            onClick={() => deleteMutation.mutate(p.id)}
                            disabled={deleteMutation.isPending}
                            className="rounded px-2 py-1 text-xs font-semibold text-red-600 hover:bg-red-50 dark:text-red-400"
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
                          onClick={() => setConfirmDeleteId(p.id)}
                          className="rounded px-2 py-1 text-xs font-medium text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950"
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
