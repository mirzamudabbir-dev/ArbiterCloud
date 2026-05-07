import { create } from 'zustand'

interface AuthState {
  accessToken: string | null
  userId: string | null
  tenantId: string | null
  role: string | null
  setAuth: (params: {
    accessToken: string
    refreshToken: string
    userId: string
    tenantId: string
    role: string
  }) => void
  clearAuth: () => void
}

function safeGetItem(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: safeGetItem('access_token'),
  userId: safeGetItem('user_id'),
  tenantId: safeGetItem('tenant_id'),
  role: safeGetItem('role'),
  setAuth({ accessToken, refreshToken, userId, tenantId, role }) {
    localStorage.setItem('access_token', accessToken)
    localStorage.setItem('refresh_token', refreshToken)
    localStorage.setItem('user_id', userId)
    localStorage.setItem('tenant_id', tenantId)
    localStorage.setItem('role', role)
    set({ accessToken, userId, tenantId, role })
  },
  clearAuth() {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('user_id')
    localStorage.removeItem('tenant_id')
    localStorage.removeItem('role')
    set({ accessToken: null, userId: null, tenantId: null, role: null })
  },
}))
