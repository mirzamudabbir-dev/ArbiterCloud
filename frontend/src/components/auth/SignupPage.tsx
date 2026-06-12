import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { useState } from 'react'
import { post } from '@/lib/api'
import { useAuthStore } from '@/store/authStore'
import type { ApiError } from '@/lib/api'

const INPUT_CLS = 'w-full h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'
const LABEL_CLS = 'block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3'

function buildSchema(hasInvite: boolean) {
  return z
    .object({
      account_type: z.enum(['organization', 'individual']),
      tenant_name: z.string().optional(),
      email: z.string().email('Enter a valid email'),
      password: z.string().min(8, 'Password must be at least 8 characters'),
    })
    .refine(
      (data) => hasInvite || data.account_type === 'individual' || (data.tenant_name ?? '').length > 0,
      { message: 'Organisation name is required', path: ['tenant_name'] }
    )
}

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
  const [searchParams] = useSearchParams()
  const inviteToken = searchParams.get('invite')
  const hasInvite = Boolean(inviteToken)

  const schema = buildSchema(hasInvite)
  type FormData = z.infer<typeof schema>

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({
    resolver: zodResolver(schema),
    defaultValues: { account_type: 'organization' },
  })

  const accountType = watch('account_type')

  async function onSubmit(data: FormData) {
    setApiError(null)
    try {
      const res = await post<TokenResponse>('/api/v1/auth/register', {
        ...data,
        ...(inviteToken ? { invite_token: inviteToken } : {}),
      })
      setAuth({
        accessToken: res.access_token,
        refreshToken: res.refresh_token,
        userId: res.user_id,
        tenantId: res.tenant_id,
        role: res.role,
      })
      navigate(data.account_type === 'individual' ? '/onboarding/connect-runpod' : '/')
    } catch (err) {
      const e = err as ApiError
      setApiError(e.detail ?? 'Registration failed')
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
      <div className="w-full max-w-sm space-y-8">
        <div className="space-y-2">
          <div className="flex items-center gap-2.5 mb-6">
            <img src={`${import.meta.env.BASE_URL}logo-mark.svg`} alt="Arbiter" className="h-6 w-6 opacity-90" />
            <span className="font-mono text-[11px] uppercase tracking-[0.22em] text-ink-3">Arbiter Cloud</span>
          </div>
          <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ create · account ]</p>
          {hasInvite ? (
            <p className="font-mono text-[12px] text-ink-4">You've been invited to join a workspace.</p>
          ) : (
            <p className="font-mono text-[12px] text-ink-4">
              Already have one?{' '}
              <Link to="/login" className="text-ink-3 underline underline-offset-2 hover:text-ink transition-colors duration-[120ms]">
                Sign in
              </Link>
            </p>
          )}
        </div>

        {apiError && (
          <div role="alert" className="rounded-[2px] border border-danger/30 bg-danger/5 px-4 py-3 font-mono text-[12px] text-danger">
            {apiError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
          {!hasInvite && (
            <div className="space-y-1.5">
              <span className={LABEL_CLS}>Account type</span>
              <div className="flex gap-4 pt-1">
                <label className="flex items-center gap-2 font-mono text-[12px] text-ink-2">
                  <input type="radio" value="organization" {...register('account_type')} />
                  Organization
                </label>
                <label className="flex items-center gap-2 font-mono text-[12px] text-ink-2">
                  <input type="radio" value="individual" {...register('account_type')} />
                  Individual
                </label>
              </div>
            </div>
          )}

          {!hasInvite && accountType !== 'individual' && (
            <div className="space-y-1.5">
              <label htmlFor="tenant_name" className={LABEL_CLS}>Organisation name</label>
              <input
                id="tenant_name"
                type="text"
                autoComplete="organization"
                {...register('tenant_name')}
                className={INPUT_CLS}
              />
              {'tenant_name' in errors && errors.tenant_name && (
                <p className="font-mono text-[11px] text-danger">{errors.tenant_name.message}</p>
              )}
            </div>
          )}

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
              autoComplete="new-password"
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
            {isSubmitting ? 'Creating account…' : 'Create account'}
          </button>
        </form>

        <p className="font-mono text-[11px] text-ink-3 text-center mt-4">
          Already have an account?{' '}
          <Link to="/login" className="hover:text-ink-2 transition-colors duration-[120ms]">
            Sign in →
          </Link>
        </p>
      </div>
    </div>
  )
}
