import { Outlet } from 'react-router-dom'
import NavStrip from './NavStrip'
import TopBar from './TopBar'

export default function AppLayout() {
  return (
    <div className="flex h-screen flex-col overflow-hidden bg-bg">
      <TopBar />
      <NavStrip />
      <main className="flex-1 overflow-auto p-4">
        <Outlet />
      </main>
    </div>
  )
}
