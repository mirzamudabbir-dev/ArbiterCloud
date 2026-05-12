import { NavLink } from 'react-router-dom'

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

export default function Sidebar() {
  return (
    <nav className="flex w-56 flex-shrink-0 flex-col border-r border-surface-border bg-surface-raised px-3 py-4">
      <div className="mb-6 px-2">
        <span className="text-sm font-semibold tracking-tight text-content-primary">CarbonOpt</span>
      </div>
      <ul className="space-y-0.5">
        {NAV_ITEMS.map(({ to, label }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `block rounded-md px-2 py-1.5 text-sm transition-colors ${
                  isActive
                    ? 'bg-accent-subtle font-medium text-accent'
                    : 'text-content-muted hover:bg-surface-base hover:text-content-primary'
                }`
              }
            >
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
    </nav>
  )
}
