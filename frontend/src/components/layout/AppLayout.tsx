import { useState, useEffect } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Sidebar from './Sidebar'
import TopBar from './TopBar'
import ModeBanner from './ModeBanner'

export default function AppLayout() {
  const [drawerOpen, setDrawerOpen] = useState(false)
  const location = useLocation()

  useEffect(() => {
    setDrawerOpen(false)
  }, [location.pathname])

  return (
    <div className="flex h-screen overflow-hidden bg-bg">
      {/* Mobile/tablet backdrop */}
      {drawerOpen && (
        <div
          className="fixed inset-0 z-40 lg:hidden"
          style={{ backgroundColor: 'rgba(7,9,8,0.75)' }}
          onClick={() => setDrawerOpen(false)}
          aria-hidden="true"
        />
      )}

      {/*
       * Single Sidebar instance:
       * - Desktop (lg+): participates in normal flex flow via lg:relative + lg:translate-x-0
       * - Mobile/tablet: fixed off-screen, slides in when drawerOpen
       */}
      <div
        className={[
          'fixed inset-y-0 left-0 z-50 transition-transform duration-[200ms] ease-in-out',
          'lg:relative lg:z-auto lg:translate-x-0',
          drawerOpen ? 'translate-x-0' : '-translate-x-full',
        ].join(' ')}
      >
        <Sidebar onClose={() => setDrawerOpen(false)} />
      </div>

      <div className="flex flex-1 flex-col overflow-hidden">
        <TopBar onMenuOpen={() => setDrawerOpen(true)} />
        <ModeBanner />
        <main className="flex-1 overflow-auto p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  )
}
