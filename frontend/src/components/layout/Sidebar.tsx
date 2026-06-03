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
    ? 'flex items-center border-l-2 border-accent py-2 pl-[14px] pr-4 font-mono text-[11px] uppercase tracking-[0.18em] text-ink transition-colors duration-[120ms]'
    : 'flex items-center border-l-2 border-transparent py-2 pl-[14px] pr-4 font-mono text-[11px] uppercase tracking-[0.18em] text-ink-3 transition-colors duration-[120ms] hover:text-ink-2'

export default function Sidebar() {
  const role = useAuthStore((s) => s.role)

  return (
    <nav className="flex w-[180px] flex-shrink-0 flex-col border-r border-line bg-bg py-4">
      <div className="mb-6 px-4 pb-5 border-b border-line">
        <span className="font-mono text-[11px] uppercase tracking-[0.22em] text-ink-3">
          Arbiter Cloud
        </span>
      </div>
      <ul className="flex-1">
        {NAV_ITEMS.map(({ to, label }) => (
          <li key={to}>
            <NavLink to={to} end={to === '/'} className={({ isActive }) => LINK_CLS(isActive)}>
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
      {role === 'admin' && (
        <div className="mt-auto pt-3 border-t border-line">
          <NavLink to="/admin" className={({ isActive }) => LINK_CLS(isActive)}>
            Admin Panel
          </NavLink>
        </div>
      )}
    </nav>
  )
}
