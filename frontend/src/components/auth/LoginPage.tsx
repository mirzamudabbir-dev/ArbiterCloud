import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Link, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { post } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import type { ApiError } from '@/lib/api'

const schema = z.object({
  email: z.string().email('Enter a valid email'),
  password: z.string().min(1, 'Password is required'),
})

type FormData = z.infer<typeof schema>

interface TokenResponse {
  access_token: string
  refresh_token: string
  user_id: string
  tenant_id: string
  role: string
}

const INPUT_CLS = 'w-full h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'
const LABEL_CLS = 'block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3'

export default function LoginPage() {
  const navigate = useNavigate()
  const setAuth = useAuthStore((s) => s.setAuth)
  const [apiError, setApiError] = useState<string | null>(null)
  const [isDeactivated, setIsDeactivated] = useState(false)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) })

  async function onSubmit(data: FormData) {
    setApiError(null)
    try {
      const res = await post<TokenResponse>('/api/v1/auth/login', data)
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
      if (e.code === 'account_deactivated') {
        setIsDeactivated(true)
      } else {
        setApiError(e.detail ?? 'Login failed')
      }
    }
  }

  return (
    <div className="relative flex min-h-screen items-center justify-center bg-bg px-4">
      <a
        href="https://arbitercloud.pages.dev"
        className="absolute top-8 left-10 font-mono text-[11px] tracking-[0.08em] text-ink-3 no-underline hover:text-ink-2 transition-colors duration-[120ms]"
      >
        ← ArbiterCloud
      </a>

      {isDeactivated ? (
        <div className="flex flex-col items-center text-center space-y-6 max-w-sm">
          <img src={`${import.meta.env.BASE_URL}logo-mark.svg`} alt="Arbiter" className="h-10 w-10 opacity-50" />
          <div className="space-y-2">
            <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ account · deactivated ]</p>
            <p className="font-[Fraunces] text-[22px] font-light text-ink leading-snug">Access suspended.</p>
          </div>
          <p className="font-mono text-[12px] text-ink-3 leading-relaxed">
            Your account has been deactivated by an administrator.
            <br />
            To restore access, reach out to us at{' '}
            <a
              href="mailto:contact.arbitersystems@gmail.com"
              className="text-ink-2 underline underline-offset-2 hover:text-ink transition-colors duration-[120ms]"
            >
              contact.arbitersystems@gmail.com
            </a>
          </p>
          <button
            onClick={() => setIsDeactivated(false)}
            className="font-mono text-[11px] text-ink-4 hover:text-ink-3 transition-colors duration-[120ms]"
          >
            ← Back to sign in
          </button>
        </div>
      ) : (
        <div className="w-full max-w-sm space-y-8">
          <div className="space-y-2">
            <div className="flex items-center gap-2.5 mb-6">
              <img src={`${import.meta.env.BASE_URL}logo-mark.svg`} alt="Arbiter" className="h-6 w-6 opacity-90" />
              <span className="font-mono text-[11px] uppercase tracking-[0.22em] text-ink-3">Arbiter Cloud</span>
            </div>
            <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ sign · in ]</p>
            <p className="font-mono text-[12px] text-ink-4">
              No account?{' '}
              <Link to="/signup" className="text-ink-3 underline underline-offset-2 hover:text-ink transition-colors duration-[120ms]">
                Create one
              </Link>
            </p>
          </div>

          {apiError && (
            <div role="alert" className="rounded-[2px] border border-danger/30 bg-danger/5 px-4 py-3 font-mono text-[12px] text-danger">
              {apiError}
            </div>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div className="space-y-1.5">
              <label htmlFor="email" className={LABEL_CLS}>Email</label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                {...register('email')}
                className={INPUT_CLS}
              />
              {errors.email && <p className="font-mono text-[11px] text-danger">{errors.email.message}</p>}
            </div>

            <div className="space-y-1.5">
              <label htmlFor="password" className={LABEL_CLS}>Password</label>
              <input
                id="password"
                type="password"
                autoComplete="current-password"
                {...register('password')}
                className={INPUT_CLS}
              />
              {errors.password && <p className="font-mono text-[11px] text-danger">{errors.password.message}</p>}
            </div>

            <button
              type="submit"
              disabled={isSubmitting}
              className="w-full rounded-[6px] bg-accent btn-primary-glow px-4 py-2.5 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50"
            >
              {isSubmitting ? 'Signing in…' : 'Sign in'}
            </button>
          </form>

          <p className="font-mono text-[11px] text-ink-3 text-center mt-4">
            Don't have an account?{' '}
            <Link to="/register" className="hover:text-ink-2 transition-colors duration-[120ms]">
              Request access →
            </Link>
          </p>
        </div>
      )}
    </div>
  )
}
