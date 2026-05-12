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
import PoliciesPage from '@/components/policies/PoliciesPage'
import ReportsPage from '@/components/reports/ReportsPage'
import SettingsPage from '@/components/settings/SettingsPage'
import GreenComputePage from '@/routes/green-compute'
import UnitEconomicsPage from '@/routes/unit-economics'
import EdgeNodesPage from '@/routes/edge'
import EdgeNodeDetailPage from '@/routes/edge/EdgeNodeDetail'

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
          { path: 'policies', element: <PoliciesPage /> },
          { path: 'reports', element: <ReportsPage /> },
          { path: 'settings', element: <SettingsPage /> },
          { path: 'green-compute', element: <GreenComputePage /> },
          { path: 'unit-economics', element: <UnitEconomicsPage /> },
          { path: 'edge', element: <EdgeNodesPage /> },
          { path: 'edge/:id', element: <EdgeNodeDetailPage /> },
        ],
      },
    ],
  },
])
