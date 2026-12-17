import { useState } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Header from './Header'
import Sidebar from './Sidebar'

const PAGE_TITLES = {
  '/': 'Overview',
  '/route-planner': 'Route Planner',
  '/route-analysis': 'Route Analysis',
  '/weather-forecast': 'Weather Forecast',
}

export default function AppLayout({ healthState }) {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const location = useLocation()
  const pageTitle = PAGE_TITLES[location.pathname] || 'Overview'

  return (
    <div className="flex min-h-screen bg-[#060d1b] text-slate-100">
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          title={pageTitle}
          onMenuClick={() => setSidebarOpen(true)}
          healthStatus={healthState.status}
        />

        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-7xl">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
