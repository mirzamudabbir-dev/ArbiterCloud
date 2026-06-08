import { NavLink } from 'react-router-dom'
import { useAuthStore } from '@/store/authStore'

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
]

const LINK_CLS = (isActive: boolean) =>
  isActive
    ? 'flex items-center border-l-2 border-accent py-2.5 pl-[14px] pr-4 font-mono text-[11px] uppercase tracking-[0.18em] text-ink transition-colors duration-[120ms]'
    : 'flex items-center border-l-2 border-transparent py-2.5 pl-[14px] pr-4 font-mono text-[11px] uppercase tracking-[0.18em] text-ink-3 transition-colors duration-[120ms] hover:text-ink-2'

export default function Sidebar() {
  const role = useAuthStore((s) => s.role)

  return (
    <nav
      aria-label="Main navigation"
      className="flex w-[220px] flex-shrink-0 flex-col border-r border-line bg-bg"
    >
      {/* Brand header */}
      <div className="flex items-center gap-3 border-b border-line px-4 py-5">
        <img
          src="/logo-mark.svg"
          alt="Arbiter"
          className="h-6 w-6 opacity-90"
          style={{ animation: 'compass-orient 8000ms cubic-bezier(0.4,0,0.6,1) infinite' }}
        />
        <span className="font-mono text-[11px] uppercase tracking-[0.22em] text-ink-3">
          Arbiter
        </span>
      </div>

      {/* Navigation items */}
      <ul className="flex-1 py-3">
        {NAV_ITEMS.map(({ to, label }) => (
          <li key={to}>
            <NavLink to={to} end={to === '/'} className={({ isActive }) => LINK_CLS(isActive)}>
              {label}
            </NavLink>
          </li>
        ))}
      </ul>

      {/* Admin section */}
      {role === 'admin' && (
        <div className="border-t border-line py-3">
          <NavLink to="/admin" className={({ isActive }) => LINK_CLS(isActive)}>
            Admin Panel
          </NavLink>
        </div>
      )}
    </nav>
  )
}
