import { createBrowserRouter } from 'react-router-dom'
import RequireAuth from '@/components/auth/RequireAuth'
import AppLayout from '@/components/layout/AppLayout'
import LoginPage from '@/components/auth/LoginPage'
import SignupPage from '@/components/auth/SignupPage'
import OverviewPage from '@/components/overview/OverviewPage'
import PlaceholderPage from '@/components/shared/PlaceholderPage'

export const router = createBrowserRouter([
  {
    path: '/login',
    element: <LoginPage />,
  },
  {
    path: '/signup',
    element: <SignupPage />,
  },
  {
    element: <RequireAuth />,
    children: [
      {
        element: <AppLayout />,
        children: [
          { index: true, element: <OverviewPage /> },
          { path: 'workloads', element: <PlaceholderPage title="Workloads" /> },
          { path: 'recommendations', element: <PlaceholderPage title="Recommendations" /> },
          { path: 'validation', element: <PlaceholderPage title="Validation" /> },
          { path: 'policies', element: <PlaceholderPage title="Policies" /> },
          { path: 'reports', element: <PlaceholderPage title="Reports" /> },
          { path: 'settings', element: <PlaceholderPage title="Settings" /> },
        ],
      },
    ],
  },
])
