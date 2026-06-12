import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'
import type { Tenant } from '@/types/api'

export function useTenant() {
  return useQuery<Tenant>({
    queryKey: ['tenant'],
    queryFn: () => get<Tenant>('/api/v1/tenants/me'),
  })
}
