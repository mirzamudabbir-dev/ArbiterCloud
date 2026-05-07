import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Link, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { post } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import type { ApiError } from '@/lib/api'

const schema = z.object({
  tenant_name: z.string().min(1, 'Organisation name is required'),
  email: z.string().email('Enter a valid email'),
  password: z.string().min(8, 'Password must be at least 8 characters'),
})

type FormData = z.infer<typeof schema>

interface TokenResponse {
  access_token: string
  refresh_token: string
  user_id: string
  tenant_id: string
  role: string
}

export default function SignupPage() {
  const navigate = useNavigate()
  const setAuth = useAuthStore((s) => s.setAuth)
  const [apiError, setApiError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) })

  async function onSubmit(data: FormData) {
    setApiError(null)
    try {
      const res = await post<TokenResponse>('/api/v1/auth/register', data)
      setAuth({
        accessToken: res.access_token,
        refreshToken: res.refresh_token,
        userId: res.user_id,
        tenantId: res.tenant_id,
        role: res.role,
      })
      navigate('/')
    } catch (err) {
      const e = err as ApiError
      setApiError(e.detail ?? 'Registration failed')
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-surface-base px-4">
      <div className="w-full max-w-sm space-y-6">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-content-primary">Create account</h1>
          <p className="text-sm text-content-muted">
            Already have one?{' '}
            <Link to="/login" className="text-accent hover:text-accent-hover underline-offset-2 hover:underline">
              Sign in
            </Link>
          </p>
        </div>

        {apiError && (
          <div role="alert" className="rounded-md bg-status-error/10 px-4 py-3 text-sm text-status-error">
            {apiError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          <div className="space-y-1">
            <label htmlFor="tenant_name" className="block text-sm font-medium text-content-primary">
              Organisation name
            </label>
            <input
              id="tenant_name"
              type="text"
              autoComplete="organization"
              {...register('tenant_name')}
              className="w-full rounded-md border border-surface-border bg-surface-raised px-3 py-2 text-sm text-content-primary placeholder:text-content-muted focus:outline-none focus:ring-2 focus:ring-accent"
            />
            {errors.tenant_name && <p className="text-xs text-status-error">{errors.tenant_name.message}</p>}
          </div>

          <div className="space-y-1">
            <label htmlFor="email" className="block text-sm font-medium text-content-primary">
              Email
            </label>
            <input
              id="email"
              type="email"
              autoComplete="email"
              {...register('email')}
              className="w-full rounded-md border border-surface-border bg-surface-raised px-3 py-2 text-sm text-content-primary placeholder:text-content-muted focus:outline-none focus:ring-2 focus:ring-accent"
            />
            {errors.email && <p className="text-xs text-status-error">{errors.email.message}</p>}
          </div>

          <div className="space-y-1">
            <label htmlFor="password" className="block text-sm font-medium text-content-primary">
              Password
            </label>
            <input
              id="password"
              type="password"
              autoComplete="new-password"
              {...register('password')}
              className="w-full rounded-md border border-surface-border bg-surface-raised px-3 py-2 text-sm text-content-primary placeholder:text-content-muted focus:outline-none focus:ring-2 focus:ring-accent"
            />
            {errors.password && <p className="text-xs text-status-error">{errors.password.message}</p>}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="w-full rounded-md bg-accent px-4 py-2 text-sm font-medium text-white hover:bg-accent-hover disabled:opacity-50"
          >
            {isSubmitting ? 'Creating account…' : 'Create account'}
          </button>
        </form>
      </div>
    </div>
  )
}
