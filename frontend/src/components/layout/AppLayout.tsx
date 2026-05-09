import { Outlet, useLocation } from 'react-router-dom'
import ModeBanner from './ModeBanner'
import Sidebar from './Sidebar'
import TopBar from './TopBar'

const PAGE_TITLES: Record<string, string> = {
  '/': 'Overview',
  '/workloads': 'Workloads',
  '/recommendations': 'Recommendations',
  '/validation': 'Validation',
  '/policies': 'Policies',
  '/reports': 'Reports',
  '/settings': 'Settings',
  '/green-compute': 'Green Compute',
}

export default function AppLayout() {
  const { pathname } = useLocation()
  const title = PAGE_TITLES[pathname] ?? 'Carbon Optimization Platform'

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-surface-base">
      <ModeBanner />
      <div className="flex flex-1 overflow-hidden">
        <Sidebar />
        <div className="flex flex-1 flex-col overflow-hidden">
          <TopBar title={title} />
          <main className="flex-1 overflow-auto p-6">
            <Outlet />
          </main>
        </div>
      </div>
    </div>
  )
}
