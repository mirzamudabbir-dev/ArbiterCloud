import { NavLink } from 'react-router-dom'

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

export default function NavStrip() {
  return (
    <nav
      aria-label="Main navigation"
      className="flex flex-shrink-0 items-end border-b border-line bg-bg-2 px-5 overflow-x-auto"
    >
      <ul className="flex">
        {NAV_ITEMS.map(({ to, label }) => (
          <li key={to}>
            <NavLink
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                isActive
                  ? 'flex items-center border-b-2 border-accent px-4 pb-2 pt-2.5 font-mono text-[11px] uppercase tracking-[0.12em] text-ink transition-colors duration-[120ms] whitespace-nowrap'
                  : 'flex items-center border-b-2 border-transparent px-4 pb-2 pt-2.5 font-mono text-[11px] uppercase tracking-[0.12em] text-ink-3 transition-colors duration-[120ms] hover:text-ink-2 whitespace-nowrap'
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
