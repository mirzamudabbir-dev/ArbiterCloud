import { NavLink, Outlet } from 'react-router-dom'

const ADMIN_NAV = [
  { to: '/admin/invites', label: 'Invites' },
  { to: '/admin/waitlist', label: 'Waitlist' },
  { to: '/admin/users', label: 'Users' },
  { to: '/admin/tenants', label: 'Tenants' },
  { to: '/admin/system', label: 'System' },
  { to: '/admin/audit', label: 'Audit' },
]

export default function AdminLayout() {
  return (
    <div className="flex flex-col h-full">
      <nav
        aria-label="Admin navigation"
        className="flex flex-shrink-0 items-end border-b border-line bg-bg-2 px-5 overflow-x-auto"
      >
        <ul className="flex">
          {ADMIN_NAV.map(({ to, label }) => (
            <li key={to}>
              <NavLink
                to={to}
                className={({ isActive }) =>
                  isActive
                    ? 'flex items-center border-b-2 border-accent px-4 pb-2 pt-2.5 font-mono text-[10px] uppercase tracking-[0.18em] text-ink transition-colors duration-[120ms] whitespace-nowrap'
                    : 'flex items-center border-b-2 border-transparent px-4 pb-2 pt-2.5 font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3 transition-colors duration-[120ms] hover:text-ink-2 whitespace-nowrap'
                }
              >
                {label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>
      <div className="flex-1 overflow-auto p-5">
        <Outlet />
      </div>
    </div>
  )
}
