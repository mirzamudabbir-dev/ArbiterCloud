import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { get, post } from '@/lib/api'
import type { ApiError } from '@/lib/api'
import type { BusinessMetric } from '@/types/api'

const schema = z.object({
  name: z.string().min(1, 'Name is required'),
  unit: z.string().min(1, 'Unit is required'),
  description: z.string(),
})

type FormData = z.infer<typeof schema>

const INPUT_CLS = 'w-full h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'
const LABEL_CLS = 'mb-1 block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3'

export default function MetricManager() {
  const qc = useQueryClient()

  const { data: metrics = [], isLoading } = useQuery<BusinessMetric[]>({
    queryKey: ['unit-economics', 'metrics'],
    queryFn: () => get<BusinessMetric[]>('/api/v1/unit-economics/metrics'),
  })

  const { mutate: createMetric, isPending, isError, error } = useMutation<BusinessMetric, ApiError, FormData>({
    mutationFn: (data) => post<BusinessMetric>('/api/v1/unit-economics/metrics', data),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['unit-economics', 'metrics'] })
      reset()
    },
  })

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<FormData>({ resolver: zodResolver(schema) })

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
      <section aria-labelledby="metrics-list-heading" className="rounded border border-line bg-bg-2 p-5">
        <p id="metrics-list-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ business · metrics ]
        </p>
        {isLoading && <p className="font-mono text-[11px] text-ink-4">Loading…</p>}
        {!isLoading && metrics.length === 0 && (
          <p className="font-mono text-[11px] text-ink-4">No metrics defined yet.</p>
        )}
        {metrics.length > 0 && (
          <ul className="divide-y divide-line">
            {metrics.map((m) => (
              <li key={m.id} className="py-3">
                <p className="font-mono text-[13px] text-ink">{m.name}</p>
                <p className="mt-0.5 font-mono text-[11px] text-ink-4">
                  unit: <span className="text-ink-3">{m.unit}</span>
                  {m.description && <> · {m.description}</>}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-labelledby="create-metric-heading" className="rounded border border-line bg-bg-2 p-5">
        <p id="create-metric-heading" className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
          [ define · new · metric ]
        </p>
        <form onSubmit={handleSubmit((data) => createMetric(data))} noValidate className="space-y-4">
          <div>
            <label htmlFor="metric-name" className={LABEL_CLS}>
              Name <span aria-hidden="true" className="text-danger">*</span>
            </label>
            <input
              id="metric-name"
              type="text"
              placeholder="successful_interaction"
              {...register('name')}
              className={INPUT_CLS}
            />
            {errors.name && (
              <p role="alert" className="mt-1 font-mono text-[11px] text-danger">{errors.name.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="metric-unit" className={LABEL_CLS}>
              Unit <span aria-hidden="true" className="text-danger">*</span>
            </label>
            <input
              id="metric-unit"
              type="text"
              placeholder="interaction"
              {...register('unit')}
              className={INPUT_CLS}
            />
            {errors.unit && (
              <p role="alert" className="mt-1 font-mono text-[11px] text-danger">{errors.unit.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="metric-description" className={LABEL_CLS}>
              Description
            </label>
            <input
              id="metric-description"
              type="text"
              placeholder="Optional description"
              {...register('description')}
              className={INPUT_CLS}
            />
          </div>

          {isError && (
            <p role="alert" className="font-mono text-[11px] text-danger">
              {error.detail ?? 'Failed to create metric.'}
            </p>
          )}

          <button
            type="submit"
            disabled={isPending}
            className="rounded-[6px] bg-accent px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent"
          >
            {isPending ? 'Saving…' : 'Create metric'}
          </button>
        </form>
      </section>
    </div>
  )
}
