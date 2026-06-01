import { useQuery } from '@tanstack/react-query'
import { useAuthStore } from '@/store/authStore'
import { useNavigate } from 'react-router-dom'
import { get } from '@/lib/api'

interface ModeResponse {
  mode: 'shadow' | 'advisory' | 'gated' | 'autonomous'
  policy_class_overrides: unknown[]
}

const MODE_DOT: Record<ModeResponse['mode'], string> = {
  shadow:     '#3d433f',
  advisory:   '#6b736d',
  gated:      '#ffb86b',
  autonomous: '#7cffb2',
}

const MODE_TEXT: Record<ModeResponse['mode'], string> = {
  shadow:     '#6b736d',
  advisory:   '#6b736d',
  gated:      '#ffb86b',
  autonomous: '#7cffb2',
}

export default function TopBar() {
  const clearAuth = useAuthStore((s) => s.clearAuth)
  const navigate = useNavigate()

  const { data } = useQuery<ModeResponse>({
    queryKey: ['tenant-mode'],
    queryFn: () => get<ModeResponse>('/api/v1/tenants/me/mode'),
  })

  const mode = data?.mode ?? 'shadow'

  function handleSignOut() {
    clearAuth()
    navigate('/login')
  }

  return (
    <header className="flex h-11 flex-shrink-0 items-center justify-between border-b border-line bg-bg-2 px-5">
      <div className="flex items-center gap-3">
        <img src="/logo-mark.svg" alt="Arbiter" className="h-6 w-6 opacity-90" />
        <span className="font-mono text-[11px] uppercase tracking-[0.22em] text-ink-3">
          Arbiter Cloud
        </span>
      </div>

      <div className="flex items-center gap-5">
        <span className="flex items-center gap-1.5">
          <span
            className="inline-block h-1.5 w-1.5 rounded-full"
            style={{ backgroundColor: MODE_DOT[mode] }}
            aria-hidden="true"
          />
          <span
            className="font-mono text-[10px] uppercase tracking-[0.1em]"
            style={{ color: MODE_TEXT[mode] }}
          >
            {mode}
          </span>
        </span>
        <button
          onClick={handleSignOut}
          className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4 transition-colors duration-[120ms] hover:text-ink-3"
        >
          sign out
        </button>
      </div>
    </header>
  )
}
