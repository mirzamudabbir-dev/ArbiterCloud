import { NavLink } from 'react-router-dom'
import { useAuthStore } from '@/store/authStore'

const NAV_ITEMS = [
  { to: '/',               label: 'Overview'    },
  { to: '/workloads',      label: 'Workloads'   },
  { to: '/recommendations',label: 'Recs'        },
  { to: '/validation',     label: 'Validation'  },
  { to: '/policies',       label: 'Policies'    },
  { to: '/reports',        label: 'Reports'     },
  { to: '/green-compute',  label: 'Green'       },
  { to: '/unit-economics', label: 'Unit Econ'   },
  { to: '/edge',           label: 'Edge'        },
  { to: '/settings',       label: 'Settings'    },
]

const LINK_BASE = 'flex items-center border-b-2 px-4 pb-2 pt-2.5 font-mono text-[11px] uppercase tracking-[0.12em] transition-colors duration-[120ms] whitespace-nowrap'

export default function NavStrip() {
  const role = useAuthStore((s) => s.role)

  return (
    <nav
      aria-label="Main navigation"
      className="flex flex-shrink-0 items-end border-b border-line bg-bg-2 px-5 overflow-x-auto"
    >
      <ul className="flex flex-1">
        {NAV_ITEMS.map(({ to, label }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                isActive
                  ? `${LINK_BASE} border-accent text-ink`
                  : `${LINK_BASE} border-transparent text-ink-3 hover:text-ink-2`
              }
            >
              {label}
            </NavLink>
          </li>
        ))}
      </ul>
      {role === 'admin' && (
        <ul className="flex border-l border-line pl-3 ml-3">
          <li>
            <NavLink
              to="/admin"
              className={({ isActive }) =>
                isActive
                  ? `${LINK_BASE} border-accent text-ink`
                  : `${LINK_BASE} border-transparent text-ink-4 hover:text-ink-3`
              }
            >
              Admin
            </NavLink>
          </li>
        </ul>
      )}
    </nav>
  )
}
