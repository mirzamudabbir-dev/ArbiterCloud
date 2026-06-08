import { useAuthStore } from '@/store/authStore'
import { useNavigate } from 'react-router-dom'

interface TopBarProps {
  onMenuOpen?: () => void
}

export default function TopBar({ onMenuOpen }: TopBarProps) {
  const clearAuth = useAuthStore((s) => s.clearAuth)
  const navigate = useNavigate()

  function handleSignOut() {
    clearAuth()
    navigate('/login')
  }

  return (
    <header className="flex h-10 flex-shrink-0 items-center justify-between border-b border-line bg-bg-2 px-4 lg:justify-end lg:px-5">
      {/* Mobile: hamburger + brand */}
      <div className="flex items-center gap-3 lg:hidden">
        <button
          onClick={onMenuOpen}
          aria-label="Open navigation menu"
          className="flex h-8 w-8 items-center justify-center rounded text-ink-3 hover:text-ink transition-colors duration-[120ms] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent"
        >
          <svg width="16" height="12" viewBox="0 0 16 12" fill="none" aria-hidden="true">
            <rect width="16" height="1.5" rx="0.75" fill="currentColor" />
            <rect y="5.25" width="16" height="1.5" rx="0.75" fill="currentColor" />
            <rect y="10.5" width="16" height="1.5" rx="0.75" fill="currentColor" />
          </svg>
        </button>
        <div className="flex items-center gap-2">
          <img src={`${import.meta.env.BASE_URL}logo-mark.svg`} alt="" className="h-4 w-4 opacity-80" aria-hidden="true" />
          <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3">
            Arbiter
          </span>
        </div>
      </div>

      <button
        onClick={handleSignOut}
        className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4 transition-colors duration-[120ms] hover:text-ink-3"
      >
        sign out
      </button>
    </header>
  )
}
