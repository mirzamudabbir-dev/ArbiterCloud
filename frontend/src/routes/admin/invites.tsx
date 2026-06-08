import { useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { del, get, post } from '@/lib/api'
import InviteRow from '@/components/admin/InviteRow'
import type { InviteRowData } from '@/components/admin/InviteRow'

interface InviteListResponse {
  items: InviteRowData[]
  total: number
  page: number
  limit: number
}

interface InviteCreateResponse extends InviteRowData {
  invite_url: string
}

const INPUT_CLS = 'h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'
const LABEL_CLS = 'block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3 mb-1'

export default function InvitesPage() {
  const qc = useQueryClient()
  const [emailInput, setEmailInput] = useState('')
  const [generatedUrl, setGeneratedUrl] = useState<string | null>(null)
  const urlRef = useRef<HTMLInputElement>(null)
  const [statusFilter, setStatusFilter] = useState<string>('')
  const [revokingToken, setRevokingToken] = useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['admin', 'invites', statusFilter],
    queryFn: () =>
      get<InviteListResponse>(
        `/api/v1/admin/invites?limit=100${statusFilter ? `&status=${statusFilter}` : ''}`
      ),
    refetchInterval: 60_000,
  })

  const createMutation = useMutation({
    mutationFn: (email: string | null) =>
      post<InviteCreateResponse>('/api/v1/admin/invites', { email: email || null }),
    onSuccess: (res) => {
      setGeneratedUrl(res.invite_url)
      setTimeout(() => {
        navigator.clipboard.writeText(res.invite_url).catch(() => undefined)
        urlRef.current?.select()
      }, 50)
      void qc.invalidateQueries({ queryKey: ['admin', 'invites'] })
    },
  })

  const revokeMutation = useMutation({
    mutationFn: (token: string) => del(`/api/v1/admin/invites/${token}`),
    onSuccess: () => {
      setRevokingToken(null)
      void qc.invalidateQueries({ queryKey: ['admin', 'invites'] })
    },
    onError: () => setRevokingToken(null),
  })

  function handleGenerate() {
    createMutation.mutate(emailInput.trim() || null)
    setEmailInput('')
    setGeneratedUrl(null)
  }

  function handleRevoke(token: string) {
    setRevokingToken(token)
    revokeMutation.mutate(token)
  }

  return (
    <div className="space-y-6 max-w-5xl">
      <div>
        <h1 className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3 mb-4">
          [ admin · invites ]
        </h1>
      </div>

      {/* Generate invite */}
      <div className="rounded-[8px] border border-line bg-bg-2 p-5 space-y-4">
        <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-3">Generate invite</p>
        <div className="flex items-end gap-3">
          <div className="flex-1 max-w-xs">
            <label htmlFor="invite-email" className={LABEL_CLS}>Email (optional)</label>
            <input
              id="invite-email"
              type="email"
              className={`${INPUT_CLS} w-full`}
              placeholder="any user"
              value={emailInput}
              onChange={(e) => setEmailInput(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleGenerate()}
            />
          </div>
          <button
            onClick={handleGenerate}
            disabled={createMutation.isPending}
            className="h-9 rounded-[6px] bg-accent btn-primary-glow px-4 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50"
          >
            {createMutation.isPending ? 'Generating…' : 'Generate'}
          </button>
        </div>
        {createMutation.isError && (
          <p className="font-mono text-[11px] text-danger">Failed to generate invite.</p>
        )}
        {generatedUrl && (
          <div className="space-y-1.5">
            <label className={LABEL_CLS}>Invite URL — copied to clipboard</label>
            <div className="flex items-center gap-2">
              <input
                ref={urlRef}
                readOnly
                value={generatedUrl}
                className={`${INPUT_CLS} flex-1 text-accent`}
                onClick={() => urlRef.current?.select()}
              />
              <button
                onClick={() => navigator.clipboard.writeText(generatedUrl).catch(() => undefined)}
                className="h-9 px-3 font-mono text-[11px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink transition-colors duration-[120ms]"
              >
                Copy
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Invites table */}
      <div className="rounded-[4px] border border-line overflow-hidden">
        <div className="flex items-center justify-between px-4 py-3 border-b border-line">
          <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-3">
            {data ? `${data.total} invite${data.total !== 1 ? 's' : ''}` : 'invites'}
          </p>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-7 rounded-[2px] border border-line-2 bg-bg px-2 font-mono text-[11px] text-ink-3 focus:outline-none"
          >
            <option value="">all</option>
            <option value="pending">pending</option>
            <option value="used">used</option>
            <option value="expired">expired</option>
            <option value="revoked">revoked</option>
          </select>
        </div>
        <table className="w-full">
          <thead>
            <tr className="border-b border-line">
              {['Email', 'Token', 'Created', 'Expires', 'Status', 'Used By', 'Actions'].map((h) => (
                <th key={h} className="px-4 py-3 text-left font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {isLoading ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">
                  loading…
                </td>
              </tr>
            ) : !data?.items.length ? (
              <tr>
                <td colSpan={7} className="px-4 py-8 text-center font-mono text-[11px] text-ink-4">
                  No invites.
                </td>
              </tr>
            ) : (
              data.items.map((invite) => (
                <InviteRow
                  key={invite.id}
                  invite={invite}
                  onRevoke={handleRevoke}
                  isRevoking={revokingToken === invite.token}
                />
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
