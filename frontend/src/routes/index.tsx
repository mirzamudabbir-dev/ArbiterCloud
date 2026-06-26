import { createBrowserRouter } from 'react-router-dom'
import RequireAuth from '@/components/auth/RequireAuth'
import AdminRoute from '@/components/auth/AdminRoute'
import AppLayout from '@/components/layout/AppLayout'
import AdminLayout from '@/components/admin/AdminLayout'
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
import WorkloadGroupsPage from '@/routes/workload-groups'
import WorkloadGroupDetailPage from '@/routes/workload-groups/[id]'
import AdminIndexPage from '@/routes/admin'
import InvitesPage from '@/routes/admin/invites'
import WaitlistPage from '@/routes/admin/waitlist'
import UsersPage from '@/routes/admin/users'
import TenantsPage from '@/routes/admin/tenants'
import SystemPage from '@/routes/admin/system'
import AuditPage from '@/routes/admin/audit'
import OnboardingConnectRunPodPage from '@/routes/onboarding'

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
    path: '/register',
    element: <SignupPage />,
  },
  {
    element: <RequireAuth />,
    children: [
      { path: 'onboarding/connect-runpod', element: <OnboardingConnectRunPodPage /> },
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
          { path: 'workload-groups', element: <WorkloadGroupsPage /> },
          { path: 'workload-groups/:id', element: <WorkloadGroupDetailPage /> },
          {
            path: 'admin',
            element: <AdminRoute />,
            children: [
              {
                element: <AdminLayout />,
                children: [
                  { index: true, element: <AdminIndexPage /> },
                  { path: 'invites', element: <InvitesPage /> },
                  { path: 'waitlist', element: <WaitlistPage /> },
                  { path: 'users', element: <UsersPage /> },
                  { path: 'tenants', element: <TenantsPage /> },
                  { path: 'system', element: <SystemPage /> },
                  { path: 'audit', element: <AuditPage /> },
                ],
              },
            ],
          },
        ],
      },
    ],
  },
], { basename: import.meta.env.BASE_URL })
