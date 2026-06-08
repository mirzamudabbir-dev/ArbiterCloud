import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { get, patch } from '@/lib/api'

interface UserRow {
  id: string
  email: string
  tenant_id: string
  role: 'admin' | 'engineer' | 'esg_viewer' | string
  is_active: boolean
  created_at: string
  updated_at: string
}

const ROLE_DOT: Record<string, string> = {
  admin: '#7cffb2',
  engineer: '#b6bdb7',
  esg_viewer: '#6b736d',
}

const ROLE_LABEL: Record<string, string> = {
  admin: 'admin',
  engineer: 'engineer',
  esg_viewer: 'esg viewer',
}

export default function UsersPage() {
  const qc = useQueryClient()
  const [search, setSearch] = useState('')
  const [editingRole, setEditingRole] = useState<string | null>(null)

  const { data: users = [], isLoading } = useQuery({
    queryKey: ['admin', 'users'],
    queryFn: () => get<UserRow[]>('/api/v1/admin/users?limit=200'),
  })

  const updateMutation = useMutation({
    mutationFn: ({ id, body }: { id: string; body: { role?: string; is_active?: boolean } }) =>
      patch<UserRow>(`/api/v1/admin/users/${id}`, body),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['admin', 'users'] }),
  })

  const filtered = users.filter(
    (u) =>
      !search ||
      u.email.toLowerCase().includes(search.toLowerCase()) ||
      u.tenant_id.toLowerCase().includes(search.toLowerCase())
  )

  return (
    <div className="space-y-5 max-w-6xl">
      <div className="flex items-center justify-between">
        <h1 className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ admin · users ]
        </h1>
        <input
          type="search"
          placeholder="Search by email…"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="h-9 w-56 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]"
        />
      </div>

      <div className="rounded-[4px] border border-line overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-line">
              {['Name / Email', 'Tenant', 'Role', 'Last Active', 'Active', 'Created'].map((h) => (
                <th key={h} className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">loading…</td>
              </tr>
            ) : !filtered.length ? (
              <tr>
                <td colSpan={5} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">No users.</td>
              </tr>
            ) : (
              filtered.map((user) => (
                <tr key={user.id} className="border-b border-line hover:bg-bg-2 transition-colors duration-[80ms]">
                  <td className="px-4 py-3">
                    <div className="font-mono text-[13px] text-ink">{user.email}</div>
                    <div className="font-mono text-[10px] text-ink-4">{user.id.slice(0, 8)}…</div>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                    {user.tenant_id.slice(0, 8)}…
                  </td>
                  <td className="px-4 py-3">
                    {editingRole === user.id ? (
                      <select
                        autoFocus
                        defaultValue={user.role}
                        onBlur={() => setEditingRole(null)}
                        onChange={(e) => {
                          setEditingRole(null)
                          updateMutation.mutate({ id: user.id, body: { role: e.target.value } })
                        }}
                        className="h-7 rounded-[2px] border border-accent bg-bg px-2 font-mono text-[11px] text-ink focus:outline-none"
                      >
                        <option value="admin">admin</option>
                        <option value="engineer">engineer</option>
                        <option value="esg_viewer">esg viewer</option>
                      </select>
                    ) : (
                      <button
                        onClick={() => setEditingRole(user.id)}
                        className="inline-flex items-center gap-1.5 hover:opacity-80 transition-opacity"
                        title="Click to change role"
                      >
                        <span
                          className="inline-block h-1 w-1 rounded-full flex-shrink-0"
                          style={{ backgroundColor: ROLE_DOT[user.role] ?? '#6b736d' }}
                          aria-hidden="true"
                        />
                        <span className="font-mono text-[11px] text-ink-3">
                          {ROLE_LABEL[user.role] ?? user.role}
                        </span>
                      </button>
                    )}
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                    {new Date(user.updated_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3">
                    <button
                      onClick={() =>
                        updateMutation.mutate({ id: user.id, body: { is_active: !user.is_active } })
                      }
                      className={`relative inline-flex h-4 w-8 items-center rounded-full transition-colors duration-[180ms] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${
                        user.is_active ? 'bg-accent' : 'bg-line-2'
                      }`}
                      role="switch"
                      aria-checked={user.is_active}
                      aria-label={`Toggle ${user.email} active status`}
                    >
                      <span
                        className={`inline-block h-3 w-3 rounded-full bg-bg transition-transform duration-[180ms] ${
                          user.is_active ? 'translate-x-4' : 'translate-x-0.5'
                        }`}
                      />
                    </button>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                    {new Date(user.created_at).toLocaleDateString()}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
