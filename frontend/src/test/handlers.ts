import { http, HttpResponse } from 'msw'

export const handlers = [
  http.post('/api/v1/auth/login', () =>
    HttpResponse.json({
      access_token: 'test-access-token',
      refresh_token: 'test-refresh-token',
      user_id: 'user-uuid',
      tenant_id: 'tenant-uuid',
      role: 'admin',
    })
  ),
  http.post('/api/v1/auth/register', () =>
    HttpResponse.json(
      {
        access_token: 'test-access-token',
        refresh_token: 'test-refresh-token',
        user_id: 'user-uuid',
        tenant_id: 'tenant-uuid',
        role: 'admin',
      },
      { status: 201 }
    )
  ),
  http.get('/api/v1/tenants/me/mode', () =>
    HttpResponse.json({ mode: 'shadow', policy_class_overrides: [] })
  ),
  http.get('/api/v1/reports/summary', () =>
    HttpResponse.json({
      total_cost_saved_usd: 1234.56,
      total_co2e_saved_kg: 89.3,
      recommendations_applied_this_week: 12,
    })
  ),
  http.get('/api/v1/validation/summary', () =>
    HttpResponse.json({ variance_p50: 0.08, variance_p90: 0.19, period_days: 30 })
  ),
]
