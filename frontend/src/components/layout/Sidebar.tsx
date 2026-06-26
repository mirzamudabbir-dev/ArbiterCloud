import { NavLink } from 'react-router-dom'
import { useAuthStore } from '@/store/authStore'
import { useTenant } from '@/hooks/useTenant'

interface SidebarProps {
  onClose?: () => void
}

interface NavItem {
  to: string
  label: string
}

const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Overview' },
  { to: '/workloads', label: 'Workloads' },
  { to: '/recommendations', label: 'Recommendations' },
  { to: '/validation', label: 'Validation' },
  { to: '/policies', label: 'Policies' },
  { to: '/reports', label: 'Reports' },
  { to: '/settings', label: 'Settings' },
  { to: '/green-compute', label: 'Green Compute' },
  { to: '/unit-economics', label: 'Unit Economics' },
  { to: '/edge', label: 'Edge Nodes' },
  { to: '/workload-groups', label: 'Job Groups' },
]

const LINK_CLS = (isActive: boolean) =>
  isActive
    ? 'flex items-center border-l-2 border-accent py-2.5 pl-[14px] pr-4 font-mono text-[11px] uppercase tracking-[0.18em] text-ink transition-colors duration-[120ms]'
    : 'flex items-center border-l-2 border-transparent py-2.5 pl-[14px] pr-4 font-mono text-[11px] uppercase tracking-[0.18em] text-ink-3 transition-colors duration-[120ms] hover:text-ink-2'

export default function Sidebar({ onClose }: SidebarProps) {
  const role = useAuthStore((s) => s.role)
  const { data: tenant } = useTenant()
  const navItems = NAV_ITEMS.filter(
    (item) => !(item.to === '/policies' && tenant?.account_type === 'individual')
  )

  return (
    <nav
      aria-label="Main navigation"
      className="flex h-full w-[220px] flex-shrink-0 flex-col border-r border-line bg-bg"
    >
      {/* Brand header */}
      <div className="flex items-center gap-3 border-b border-line px-4 py-5">
        <img
          src={`${import.meta.env.BASE_URL}logo-mark.svg`}
          alt="Arbiter"
          className="h-6 w-6 opacity-90"
          style={{ animation: 'compass-orient 8000ms cubic-bezier(0.4,0,0.6,1) infinite' }}
        />
        <span className="flex-1 font-mono text-[11px] uppercase tracking-[0.22em] text-ink-3">
          Arbiter
        </span>
        {onClose && (
          <button
            onClick={onClose}
            aria-label="Close navigation"
            className="-mr-1 flex h-7 w-7 items-center justify-center rounded text-ink-4 hover:text-ink-3 transition-colors duration-[120ms] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent lg:hidden"
          >
            <svg width="12" height="12" viewBox="0 0 12 12" fill="none" aria-hidden="true">
              <line x1="1" y1="1" x2="11" y2="11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
              <line x1="11" y1="1" x2="1" y2="11" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/>
            </svg>
          </button>
        )}
      </div>

      {/* Navigation items */}
      <ul className="flex-1 overflow-y-auto py-3">
        {navItems.map(({ to, label }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={to === '/'}
              className={({ isActive }) => LINK_CLS(isActive)}
              onClick={onClose}
            >
              {label}
            </NavLink>
          </li>
        ))}
      </ul>

      {/* Admin section */}
      {role === 'admin' && (
        <div className="border-t border-line py-3">
          <NavLink
            to="/admin"
            className={({ isActive }) => LINK_CLS(isActive)}
            onClick={onClose}
          >
            Admin Panel
          </NavLink>
        </div>
      )}
    </nav>
  )
}
