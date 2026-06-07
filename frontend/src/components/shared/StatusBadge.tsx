import type { WorkloadClass, WorkloadStatus } from '@/types/api'

export interface StatusBadgeProps {
  value: WorkloadStatus | WorkloadClass
  variant: 'status' | 'class'
}

const STATUS_DOT: Record<WorkloadStatus, string> = {
  pending:              '#6b736d',
  analyzing:            '#6b736d',
  ready:                '#ffb86b',
  recommendation_ready: '#7cffb2',
  data_requested:       '#ffb86b',
  running:              '#7cffb2',
  completed:            '#3d433f',
  failed:               '#ff7a6b',
}

const STATUS_TEXT_COLOR: Record<WorkloadStatus, string> = {
  pending:              '#6b736d',
  analyzing:            '#6b736d',
  ready:                '#ffb86b',
  recommendation_ready: '#6b736d',
  data_requested:       '#ffb86b',
  running:              '#7cffb2',
  completed:            '#6b736d',
  failed:               '#ff7a6b',
}

const STATUS_LABELS: Record<WorkloadStatus, string> = {
  pending:              'pending',
  analyzing:            'analyzing',
  ready:                'optimizing',
  recommendation_ready: 'rec ready',
  data_requested:       'data request',
  running:              'running',
  completed:            'completed',
  failed:               'failed',
}

const CLASS_LABELS: Record<WorkloadClass, string> = {
  latency_critical_inference: 'latency critical',
  background_inference:       'background',
  training:                   'training',
  fine_tuning:                'fine-tuning',
  eval_experiment:            'eval / exp',
}

export default function StatusBadge({ value, variant }: StatusBadgeProps) {
  if (variant === 'class') {
    const label = CLASS_LABELS[value as WorkloadClass] ?? value
    return (
      <span className="inline-flex items-center rounded-[3px] border border-line px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-[0.18em] text-ink-3">
        {label}
      </span>
    )
  }

  const status = value as WorkloadStatus
  const dotColor  = STATUS_DOT[status]  ?? '#6b736d'
  const textColor = STATUS_TEXT_COLOR[status] ?? '#6b736d'
  const label     = STATUS_LABELS[status] ?? status

  return (
    <span className="inline-flex items-center gap-1.5">
      <span
        className="inline-block h-1 w-1 rounded-full flex-shrink-0"
        style={{ backgroundColor: dotColor }}
        aria-hidden="true"
      />
      <span
        className="font-mono text-[11px]"
        style={{ color: textColor }}
      >
        {label}
      </span>
    </span>
  )
}
