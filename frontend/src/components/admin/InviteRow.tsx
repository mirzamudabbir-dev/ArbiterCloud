export interface InviteRowData {
  id: string
  email: string | null
  token: string
  created_at: string
  expires_at: string
  status: 'pending' | 'used' | 'expired' | 'revoked' | string
  used_by: string | null
}

export interface InviteRowProps {
  invite: InviteRowData
  onRevoke: (token: string) => void
  isRevoking: boolean
}

const STATUS_DOT: Record<string, string> = {
  pending: '#7cffb2',
  used: '#6b736d',
  expired: '#3d433f',
  revoked: '#ff7a6b',
}

const STATUS_TEXT: Record<string, string> = {
  pending: '#7cffb2',
  used: '#6b736d',
  expired: '#3d433f',
  revoked: '#ff7a6b',
}

export default function InviteRow({ invite, onRevoke, isRevoking }: InviteRowProps) {
  const dotColor = STATUS_DOT[invite.status] ?? '#6b736d'
  const textColor = STATUS_TEXT[invite.status] ?? '#6b736d'
  const canRevoke = invite.status === 'pending'
  const expiresDate = new Date(invite.expires_at).toLocaleDateString()
  const createdDate = new Date(invite.created_at).toLocaleDateString()

  return (
    <tr className="border-b border-line hover:bg-bg-3 transition-colors duration-[80ms]">
      <td className="px-4 py-3 font-mono text-[13px] text-ink">
        {invite.email ?? <span className="text-ink-4">open</span>}
      </td>
      <td className="px-4 py-3 font-mono text-[13px] text-ink-3">
        {invite.token.slice(0, 8)}…
      </td>
      <td className="px-4 py-3 font-mono text-[13px] text-ink-3">{createdDate}</td>
      <td className="px-4 py-3 font-mono text-[13px] text-ink-3">{expiresDate}</td>
      <td className="px-4 py-3">
        <span className="inline-flex items-center gap-1.5">
          <span
            className="inline-block h-1 w-1 rounded-full flex-shrink-0"
            style={{ backgroundColor: dotColor }}
            aria-hidden="true"
          />
          <span className="font-mono text-[11px]" style={{ color: textColor }}>
            {invite.status}
          </span>
        </span>
      </td>
      <td className="px-4 py-3 font-mono text-[13px] text-ink-3">
        {invite.used_by ? invite.used_by.slice(0, 8) + '…' : '—'}
      </td>
      <td className="px-4 py-3 text-right">
        <button
          onClick={() => onRevoke(invite.token)}
          disabled={!canRevoke || isRevoking}
          className={
            canRevoke
              ? 'font-mono text-[11px] uppercase tracking-[0.04em] text-ink-3 hover:border hover:border-danger hover:text-danger px-2 py-1 rounded-[4px] transition-colors duration-[180ms] disabled:opacity-40'
              : 'font-mono text-[11px] uppercase tracking-[0.04em] text-ink-4 px-2 py-1 opacity-40 cursor-not-allowed'
          }
        >
          Revoke
        </button>
      </td>
    </tr>
  )
}
