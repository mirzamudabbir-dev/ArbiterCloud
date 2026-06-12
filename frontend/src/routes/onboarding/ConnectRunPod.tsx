import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { post } from '@/lib/api'
import type { ApiError } from '@/lib/api'
import type { ExternalAccountLink } from '@/types/api'

const INPUT_CLS = 'w-full h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'
const LABEL_CLS = 'block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3'

const schema = z.object({
  api_key: z.string().min(1, 'RunPod API key is required'),
})

type FormData = z.infer<typeof schema>

export default function ConnectRunPod() {
  const navigate = useNavigate()
  const [apiError, setApiError] = useState<string | null>(null)

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<FormData>({ resolver: zodResolver(schema) })

  async function onSubmit(data: FormData) {
    setApiError(null)
    try {
      await post<ExternalAccountLink>('/api/v1/integrations/runpod/connect', data)
      navigate('/workloads')
    } catch (err) {
      const e = err as ApiError
      setApiError(e.detail ?? 'Could not connect RunPod account')
    }
  }

  return (
    <div className="w-full max-w-sm space-y-8">
      <div className="space-y-2">
        <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ connect · runpod ]</p>
        <h1 className="font-mono text-[15px] text-ink">Connect your RunPod account</h1>
        <p className="font-mono text-[12px] text-ink-4">
          We use this to read your pods, pricing, and usage. We never start, stop, or modify your pods.
        </p>
      </div>

      {apiError && (
        <div role="alert" className="rounded-[2px] border border-danger/30 bg-danger/5 px-4 py-3 font-mono text-[12px] text-danger">
          {apiError}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
        <div className="space-y-1.5">
          <label htmlFor="api_key" className={LABEL_CLS}>RunPod API key</label>
          <input
            id="api_key"
            type="password"
            autoComplete="off"
            {...register('api_key')}
            className={INPUT_CLS}
          />
          {errors.api_key && <p className="font-mono text-[11px] text-danger">{errors.api_key.message}</p>}
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="w-full rounded-[6px] bg-accent btn-primary-glow px-4 py-2.5 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50"
        >
          {isSubmitting ? 'Connecting…' : 'Connect RunPod'}
        </button>
      </form>

      <p className="font-mono text-[11px] text-ink-3 text-center mt-4">
        <button
          type="button"
          onClick={() => navigate('/workloads')}
          className="hover:text-ink-2 transition-colors duration-[120ms] underline underline-offset-2"
        >
          Skip for now
        </button>
      </p>
    </div>
  )
}
