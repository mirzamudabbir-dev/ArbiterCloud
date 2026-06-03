import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'

interface AuditEntry {
  id: string
  tenant_id: string
  user_id: string | null
  action: string
  resource_type: string
  resource_id: string
  payload: Record<string, unknown>
  created_at: string
}

interface AuditListResponse {
  items: AuditEntry[]
  total: number
  page: number
  limit: number
}

function relativeTime(isoStr: string): string {
  const diff = Date.now() - new Date(isoStr).getTime()
  const sec = Math.floor(diff / 1000)
  if (sec < 60) return `${sec}s ago`
  const min = Math.floor(sec / 60)
  if (min < 60) return `${min}m ago`
  const hr = Math.floor(min / 60)
  if (hr < 24) return `${hr}h ago`
  return `${Math.floor(hr / 24)}d ago`
}

export default function AuditPage() {
  const [page, setPage] = useState(1)
  const [actionFilter, setActionFilter] = useState('')
  const limit = 50

  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
    ...(actionFilter ? { action: actionFilter } : {}),
  })

  const { data, isLoading } = useQuery({
    queryKey: ['admin', 'audit', page, actionFilter],
    queryFn: () => get<AuditListResponse>(`/api/v1/admin/audit?${params}`),
  })

  const totalPages = data ? Math.ceil(data.total / limit) : 1

  return (
    <div className="space-y-5 max-w-7xl">
      <div className="flex items-center justify-between">
        <h1 className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ admin · audit ]
        </h1>
        <input
          type="search"
          placeholder="Filter by action…"
          value={actionFilter}
          onChange={(e) => { setActionFilter(e.target.value); setPage(1) }}
          className="h-8 w-56 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[12px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]"
        />
      </div>

      <div className="rounded-[4px] border border-line overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-line">
              {['Timestamp', 'Tenant', 'User', 'Action', 'Resource Type', 'Resource ID'].map((h) => (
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
            ) : !data?.items.length ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">No audit entries.</td>
              </tr>
            ) : (
              data.items.map((entry) => (
                <tr key={entry.id} className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
                  <td className="px-4 py-3">
                    <span
                      className="font-mono text-[11px] text-ink-3 cursor-default"
                      title={new Date(entry.created_at).toLocaleString()}
                    >
                      {relativeTime(entry.created_at)}
                    </span>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                    {entry.tenant_id.slice(0, 8)}…
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                    {entry.user_id ? entry.user_id.slice(0, 8) + '…' : '—'}
                  </td>
                  <td className="px-4 py-3">
                    <code className="font-mono text-[11px] text-ink-2 bg-bg-3 px-1.5 py-0.5 rounded-[2px]">
                      {entry.action}
                    </code>
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                    {entry.resource_type}
                  </td>
                  <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                    {entry.resource_id.slice(0, 8)}…
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
        {data && (
          <div className="flex items-center justify-between border-t border-line px-4 py-3">
            <span className="font-mono text-[11px] text-ink-3">
              {((page - 1) * limit) + 1}–{Math.min(page * limit, data.total)} of {data.total}
            </span>
            <div className="flex gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="font-mono text-[11px] text-ink-3 hover:text-ink disabled:opacity-30 px-2 transition-colors duration-[120ms]"
              >
                ←
              </button>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="font-mono text-[11px] text-ink-3 hover:text-ink disabled:opacity-30 px-2 transition-colors duration-[120ms]"
              >
                →
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
