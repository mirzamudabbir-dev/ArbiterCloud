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
      <section aria-labelledby="metrics-list-heading" className="rounded-lg border border-gray-200 p-5 dark:border-gray-700">
        <h3 id="metrics-list-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
          Business metrics
        </h3>
        {isLoading && <p className="text-sm text-gray-400">Loading…</p>}
        {!isLoading && metrics.length === 0 && (
          <p className="text-sm text-gray-500 dark:text-gray-400">No metrics defined yet.</p>
        )}
        {metrics.length > 0 && (
          <ul className="divide-y divide-gray-100 dark:divide-gray-800">
            {metrics.map((m) => (
              <li key={m.id} className="py-3">
                <p className="font-mono text-sm font-medium text-gray-900 dark:text-gray-100">{m.name}</p>
                <p className="mt-0.5 text-xs text-gray-500 dark:text-gray-400">
                  Unit: <span className="font-medium">{m.unit}</span>
                  {m.description && <> · {m.description}</>}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section aria-labelledby="create-metric-heading" className="rounded-lg border border-gray-200 p-5 dark:border-gray-700">
        <h3 id="create-metric-heading" className="mb-4 text-sm font-semibold text-gray-900 dark:text-gray-100">
          Define new metric
        </h3>
        <form onSubmit={handleSubmit((data) => createMetric(data))} noValidate className="space-y-4">
          <div>
            <label htmlFor="metric-name" className="mb-1 block text-xs font-medium text-gray-700 dark:text-gray-300">
              Name <span aria-hidden="true" className="text-red-500">*</span>
            </label>
            <input
              id="metric-name"
              type="text"
              placeholder="successful_interaction"
              {...register('name')}
              className="block w-full rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm
                text-gray-900 placeholder-gray-400
                focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500
                dark:border-gray-600 dark:bg-gray-900 dark:text-gray-100"
            />
            {errors.name && (
              <p role="alert" className="mt-1 text-xs text-red-600 dark:text-red-400">{errors.name.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="metric-unit" className="mb-1 block text-xs font-medium text-gray-700 dark:text-gray-300">
              Unit <span aria-hidden="true" className="text-red-500">*</span>
            </label>
            <input
              id="metric-unit"
              type="text"
              placeholder="interaction"
              {...register('unit')}
              className="block w-full rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm
                text-gray-900 placeholder-gray-400
                focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500
                dark:border-gray-600 dark:bg-gray-900 dark:text-gray-100"
            />
            {errors.unit && (
              <p role="alert" className="mt-1 text-xs text-red-600 dark:text-red-400">{errors.unit.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="metric-description" className="mb-1 block text-xs font-medium text-gray-700 dark:text-gray-300">
              Description
            </label>
            <input
              id="metric-description"
              type="text"
              placeholder="Optional description"
              {...register('description')}
              className="block w-full rounded-md border border-gray-300 bg-white px-3 py-1.5 text-sm
                text-gray-900 placeholder-gray-400
                focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500
                dark:border-gray-600 dark:bg-gray-900 dark:text-gray-100"
            />
          </div>

          {isError && (
            <p role="alert" className="text-xs text-red-600 dark:text-red-400">
              {error.detail ?? 'Failed to create metric.'}
            </p>
          )}

          <button
            type="submit"
            disabled={isPending}
            className="rounded-md bg-blue-600 px-4 py-1.5 text-sm font-medium text-white
              hover:bg-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500
              disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isPending ? 'Saving…' : 'Create metric'}
          </button>
        </form>
      </section>
    </div>
  )
}
