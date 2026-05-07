import type { WorkloadClass, WorkloadStatus } from '@/types/api'

export interface StatusBadgeProps {
  value: WorkloadStatus | WorkloadClass
  variant: 'status' | 'class'
}

const STATUS_STYLES: Record<WorkloadStatus, string> = {
  pending: 'bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300',
  profiling: 'bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300',
  optimizing: 'bg-purple-100 text-purple-700 dark:bg-purple-900 dark:text-purple-300',
  recommendation_ready: 'bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300',
  data_request: 'bg-yellow-100 text-yellow-700 dark:bg-yellow-900 dark:text-yellow-300',
  executing: 'bg-indigo-100 text-indigo-700 dark:bg-indigo-900 dark:text-indigo-300',
  completed: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400',
  failed: 'bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-300',
}

const CLASS_STYLES: Record<WorkloadClass, string> = {
  latency_critical_inference: 'bg-orange-100 text-orange-700 dark:bg-orange-900 dark:text-orange-300',
  background_inference: 'bg-cyan-100 text-cyan-700 dark:bg-cyan-900 dark:text-cyan-300',
  training: 'bg-violet-100 text-violet-700 dark:bg-violet-900 dark:text-violet-300',
  fine_tuning: 'bg-pink-100 text-pink-700 dark:bg-pink-900 dark:text-pink-300',
  eval_experiment: 'bg-teal-100 text-teal-700 dark:bg-teal-900 dark:text-teal-300',
}

const STATUS_LABELS: Record<WorkloadStatus, string> = {
  pending: 'Pending',
  profiling: 'Profiling',
  optimizing: 'Optimizing',
  recommendation_ready: 'Rec Ready',
  data_request: 'Data Request',
  executing: 'Executing',
  completed: 'Completed',
  failed: 'Failed',
}

const CLASS_LABELS: Record<WorkloadClass, string> = {
  latency_critical_inference: 'Latency Critical',
  background_inference: 'Background',
  training: 'Training',
  fine_tuning: 'Fine-tuning',
  eval_experiment: 'Eval / Experiment',
}

export default function StatusBadge({ value, variant }: StatusBadgeProps) {
  const style =
    variant === 'status'
      ? (STATUS_STYLES[value as WorkloadStatus] ?? 'bg-gray-100 text-gray-700')
      : (CLASS_STYLES[value as WorkloadClass] ?? 'bg-gray-100 text-gray-700')

  const label =
    variant === 'status'
      ? (STATUS_LABELS[value as WorkloadStatus] ?? value)
      : (CLASS_LABELS[value as WorkloadClass] ?? value)

  return (
    <span className={`inline-flex items-center rounded px-2 py-0.5 text-xs font-medium ${style}`}>
      {label}
    </span>
  )
}
