import { useAuthStore } from '@/store/authStore'
import { useNavigate } from 'react-router-dom'

interface TopBarProps {
  title: string
}

export default function TopBar({ title }: TopBarProps) {
  const clearAuth = useAuthStore((s) => s.clearAuth)
  const navigate = useNavigate()

  function handleSignOut() {
    clearAuth()
    navigate('/login')
  }

  return (
    <header className="flex h-12 items-center justify-between border-b border-surface-border bg-surface-raised px-4">
      <h1 className="text-sm font-semibold text-content-primary">{title}</h1>
      <button
        onClick={handleSignOut}
        className="text-xs text-content-muted hover:text-content-primary"
      >
        Sign out
      </button>
    </header>
  )
}
