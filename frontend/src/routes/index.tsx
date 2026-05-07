import { createBrowserRouter } from 'react-router-dom'
import RequireAuth from '@/components/auth/RequireAuth'
import AppLayout from '@/components/layout/AppLayout'
import LoginPage from '@/components/auth/LoginPage'
import SignupPage from '@/components/auth/SignupPage'
import OverviewPage from '@/components/overview/OverviewPage'
import WorkloadsPage from '@/components/workloads/WorkloadsPage'
import WorkloadDetailPage from '@/components/workloads/WorkloadDetailPage'
import RecommendationsPage from '@/components/recommendations/RecommendationsPage'
import ValidationPage from '@/components/validation/ValidationPage'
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
          { path: 'workloads', element: <WorkloadsPage /> },
          { path: 'workloads/:id', element: <WorkloadDetailPage /> },
          { path: 'recommendations', element: <RecommendationsPage /> },
          { path: 'validation', element: <ValidationPage /> },
          { path: 'policies', element: <PlaceholderPage title="Policies" /> },
          { path: 'reports', element: <PlaceholderPage title="Reports" /> },
          { path: 'settings', element: <PlaceholderPage title="Settings" /> },
        ],
      },
    ],
  },
])
