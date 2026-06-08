import { useAuthStore } from '@/store/authStore'
import { useNavigate } from 'react-router-dom'

export default function TopBar() {
  const clearAuth = useAuthStore((s) => s.clearAuth)
  const navigate = useNavigate()

  function handleSignOut() {
    clearAuth()
    navigate('/login')
  }

  return (
    <header className="flex h-10 flex-shrink-0 items-center justify-end border-b border-line bg-bg-2 px-5">
      <button
        onClick={handleSignOut}
        className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-4 transition-colors duration-[120ms] hover:text-ink-3"
      >
        sign out
      </button>
    </header>
  )
}
