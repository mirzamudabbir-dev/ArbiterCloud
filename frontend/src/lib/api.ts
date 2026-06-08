export interface ApiError {
  type: string
  title: string
  status: number
  detail: string
  code: string
}

function getToken(): string | null {
  return localStorage.getItem('access_token')
}

function authHeaders(): Record<string, string> {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const BASE_URL = import.meta.env['VITE_API_URL'] ?? ''
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...authHeaders(),
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  if (response.status === 401 && path !== '/api/v1/auth/login') {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('user_id')
    localStorage.removeItem('tenant_id')
    localStorage.removeItem('role')
    window.location.replace('/login')
    return undefined as T
  }

  if (!response.ok) {
    let err: ApiError
    try {
      err = (await response.json()) as ApiError
    } catch {
      err = {
        type: 'about:blank',
        title: response.statusText,
        status: response.status,
        detail: response.statusText,
        code: 'unknown',
      }
    }
    throw err
  }

  if (response.status === 204) return undefined as T
  return response.json() as Promise<T>
}

export function get<T>(path: string): Promise<T> {
  return request<T>('GET', path)
}

export function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>('POST', path, body)
}

export function put<T>(path: string, body: unknown): Promise<T> {
  return request<T>('PUT', path, body)
}

export function patch<T>(path: string, body: unknown): Promise<T> {
  return request<T>('PATCH', path, body)
}

export function del(path: string): Promise<void> {
  return request<void>('DELETE', path)
}
