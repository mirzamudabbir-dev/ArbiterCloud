import { Fragment, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { del, get, patch, post } from '@/lib/api'

interface WaitlistEntry {
  id: string
  email: string
  status: 'pending' | 'invited' | 'registered' | 'rejected'
  source: string
  notes: string | null
  invited_at: string | null
  registered_at: string | null
  created_at: string
  updated_at: string
}

interface WaitlistListResponse {
  items: WaitlistEntry[]
  total: number
  page: number
  limit: number
}

interface WaitlistInviteResponse {
  invite_url: string
  waitlist_entry: WaitlistEntry
}

type StatusFilter = '' | 'pending' | 'invited' | 'registered' | 'rejected'

const STATUS_TABS: { value: StatusFilter; label: string }[] = [
  { value: '', label: 'All' },
  { value: 'pending', label: 'Pending' },
  { value: 'invited', label: 'Invited' },
  { value: 'registered', label: 'Converted' },
  { value: 'rejected', label: 'Rejected' },
]

const STATUS_BADGE: Record<WaitlistEntry['status'], string> = {
  pending:    'text-warn border-warn/40',
  invited:    'text-accent border-accent/40',
  registered: 'text-ink-3 border-line',
  rejected:   'text-danger border-danger/40',
}

function relativeTime(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `${hrs}h ago`
  return `${Math.floor(hrs / 24)}d ago`
}

function sourceLabel(source: string): string {
  return source.replace(/_/g, ' ')
}

export default function WaitlistPage() {
  const qc = useQueryClient()
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('')
  const [inviteUrls, setInviteUrls] = useState<Record<string, string>>({})
  const [editingNotes, setEditingNotes] = useState<Record<string, string>>({})
  const [notesOpen, setNotesOpen] = useState<Record<string, boolean>>({})
  const [mutationError, setMutationError] = useState<string | null>(null)
  const urlRefs = useRef<Record<string, HTMLInputElement | null>>({})

  const { data, isLoading } = useQuery({
    queryKey: ['admin', 'waitlist', statusFilter],
    queryFn: () =>
      get<WaitlistListResponse>(
        `/api/v1/admin/waitlist?limit=100${statusFilter ? `&status=${statusFilter}` : ''}`
      ),
    refetchInterval: 60_000,
  })

  const onMutationError = (err: unknown) => {
    const e = err as { detail?: string; title?: string }
    setMutationError(e.detail ?? e.title ?? 'Action failed')
    setTimeout(() => setMutationError(null), 4000)
  }

  const inviteMutation = useMutation({
    mutationFn: (id: string) =>
      post<WaitlistInviteResponse>(`/api/v1/admin/waitlist/${id}/invite`, {}),
    onSuccess: (res, id) => {
      setInviteUrls((prev) => ({ ...prev, [id]: res.invite_url }))
      setTimeout(() => {
        navigator.clipboard.writeText(res.invite_url).catch(() => undefined)
        urlRefs.current[id]?.select()
      }, 50)
      void qc.invalidateQueries({ queryKey: ['admin', 'waitlist'] })
    },
    onError: onMutationError,
  })

  const rejectMutation = useMutation({
    mutationFn: (id: string) =>
      patch<WaitlistEntry>(`/api/v1/admin/waitlist/${id}`, { status: 'rejected' }),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['admin', 'waitlist'] }),
    onError: onMutationError,
  })

  const notesMutation = useMutation({
    mutationFn: ({ id, notes }: { id: string; notes: string }) =>
      patch<WaitlistEntry>(`/api/v1/admin/waitlist/${id}`, { notes }),
    onSuccess: (_res, { id }) => {
      setNotesOpen((prev) => ({ ...prev, [id]: false }))
      void qc.invalidateQueries({ queryKey: ['admin', 'waitlist'] })
    },
    onError: onMutationError,
  })

  const deleteMutation = useMutation({
    mutationFn: (id: string) => del(`/api/v1/admin/waitlist/${id}`),
    onSuccess: () => void qc.invalidateQueries({ queryKey: ['admin', 'waitlist'] }),
    onError: onMutationError,
  })

  const items = data?.items ?? []
  const pending = items.filter((e) => e.status === 'pending').length
  const invited = items.filter((e) => e.status === 'invited').length
  const converted = items.filter((e) => e.status === 'registered').length

  return (
    <div className="space-y-6 max-w-5xl">
      <h1 className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        [ admin · waitlist ]
      </h1>

      {mutationError && (
        <div className="rounded-[4px] border border-danger/30 bg-danger/5 px-4 py-3 font-mono text-[12px] text-danger">
          {mutationError}
        </div>
      )}

      {/* Stats */}
      <div className="grid grid-cols-4 gap-3">
        {[
          { label: 'Total', value: data?.total ?? '—' },
          { label: 'Pending', value: pending },
          { label: 'Invited', value: invited },
          { label: 'Converted', value: converted },
        ].map(({ label, value }) => (
          <div
            key={label}
            className="rounded-[6px] border border-line bg-bg-2 px-4 py-3 space-y-1"
          >
            <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4">{label}</p>
            <p className="font-mono text-[22px] text-ink">{value}</p>
          </div>
        ))}
      </div>

      {/* Tab filter */}
      <div className="flex items-center gap-0 border-b border-line">
        {STATUS_TABS.map(({ value, label }) => (
          <button
            key={value}
            onClick={() => setStatusFilter(value)}
            className={
              statusFilter === value
                ? 'border-b-2 border-accent px-4 pb-2 pt-2.5 font-mono text-[10px] uppercase tracking-[0.18em] text-ink transition-colors duration-[120ms] whitespace-nowrap'
                : 'border-b-2 border-transparent px-4 pb-2 pt-2.5 font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3 transition-colors duration-[120ms] hover:text-ink-2 whitespace-nowrap'
            }
          >
            {label}
          </button>
        ))}
      </div>

      {/* Table */}
      <div className="rounded-[4px] border border-line overflow-hidden">
        <div className="px-4 py-3 border-b border-line">
          <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-3">
            {data ? `${data.total} entr${data.total !== 1 ? 'ies' : 'y'}` : 'loading…'}
          </p>
        </div>
        <table className="w-full">
          <thead>
            <tr className="border-b border-line">
              {['Email', 'Source', 'Status', 'Signed Up', 'Notes', 'Actions'].map((h) => (
                <th
                  key={h}
                  className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3"
                >
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">
                  loading…
                </td>
              </tr>
            ) : !items.length ? (
              <tr>
                <td colSpan={6} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">
                  No entries.
                </td>
              </tr>
            ) : (
              items.map((entry) => (
                <Fragment key={entry.id}>
                  <tr
                    className="border-b border-line last:border-0 hover:bg-bg-2 transition-colors duration-[80ms]"
                  >
                    <td className="px-4 py-3 font-mono text-[12px] text-ink">{entry.email}</td>
                    <td className="px-4 py-3">
                      <span className="font-mono text-[9px] uppercase tracking-[0.08em] text-ink-4">
                        {sourceLabel(entry.source)}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex items-center rounded-[3px] border px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-[0.22em] ${STATUS_BADGE[entry.status]}`}
                      >
                        {entry.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-ink-3">
                      {relativeTime(entry.created_at)}
                    </td>
                    <td className="px-4 py-3 max-w-[160px]">
                      {entry.notes ? (
                        <span
                          className="font-mono text-[11px] text-ink-3 truncate block cursor-pointer hover:text-ink"
                          title={entry.notes}
                        >
                          {entry.notes}
                        </span>
                      ) : (
                        <span className="font-mono text-[11px] text-ink-4">—</span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        {entry.status === 'pending' && (
                          <>
                            <button
                              onClick={() => inviteMutation.mutate(entry.id)}
                              disabled={inviteMutation.isPending && inviteMutation.variables === entry.id}
                              className="font-mono text-[11px] text-ink-3 hover:text-accent transition-colors duration-[120ms] disabled:opacity-40"
                            >
                              Invite →
                            </button>
                            <button
                              onClick={() => rejectMutation.mutate(entry.id)}
                              disabled={rejectMutation.isPending && rejectMutation.variables === entry.id}
                              className="font-mono text-[11px] text-ink-3 hover:text-danger transition-colors duration-[120ms] disabled:opacity-40"
                            >
                              Reject
                            </button>
                          </>
                        )}
                        <button
                          onClick={() =>
                            setNotesOpen((prev) => ({ ...prev, [entry.id]: !prev[entry.id] }))
                          }
                          className="font-mono text-[11px] text-ink-4 hover:text-ink-2 transition-colors duration-[120ms]"
                        >
                          Notes
                        </button>
                        <button
                          onClick={() => deleteMutation.mutate(entry.id)}
                          disabled={deleteMutation.isPending && deleteMutation.variables === entry.id}
                          className="font-mono text-[11px] text-ink-4 hover:text-danger transition-colors duration-[120ms] disabled:opacity-40"
                        >
                          ×
                        </button>
                      </div>
                    </td>
                  </tr>
                  {/* Inline invite URL */}
                  {inviteUrls[entry.id] && (
                    <tr className="border-b border-line bg-bg-2">
                      <td colSpan={6} className="px-4 py-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4">
                            Invite URL
                          </span>
                          <input
                            ref={(el) => { urlRefs.current[entry.id] = el }}
                            readOnly
                            value={inviteUrls[entry.id]}
                            onClick={() => urlRefs.current[entry.id]?.select()}
                            className="flex-1 h-7 rounded-[2px] border border-line-2 bg-bg px-2 font-mono text-[11px] text-accent focus:outline-none"
                          />
                          <button
                            onClick={() =>
                              navigator.clipboard
                                .writeText(inviteUrls[entry.id] ?? '')
                                .catch(() => undefined)
                            }
                            className="font-mono text-[10px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink transition-colors duration-[120ms]"
                          >
                            Copy
                          </button>
                        </div>
                      </td>
                    </tr>
                  )}
                  {/* Inline notes editor */}
                  {notesOpen[entry.id] && (
                    <tr className="border-b border-line bg-bg-2">
                      <td colSpan={6} className="px-4 py-2">
                        <div className="flex items-center gap-2">
                          <input
                            type="text"
                            defaultValue={entry.notes ?? ''}
                            onChange={(e) =>
                              setEditingNotes((prev) => ({ ...prev, [entry.id]: e.target.value }))
                            }
                            placeholder="Add admin note…"
                            className="flex-1 h-7 rounded-[2px] border border-line-2 bg-bg px-2 font-mono text-[11px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none"
                          />
                          <button
                            onClick={() =>
                              notesMutation.mutate({
                                id: entry.id,
                                notes: editingNotes[entry.id] ?? entry.notes ?? '',
                              })
                            }
                            disabled={notesMutation.isPending}
                            className="h-7 px-3 rounded-[6px] bg-accent btn-primary-glow font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50"
                          >
                            Save
                          </button>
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
    </div>
  )
}
