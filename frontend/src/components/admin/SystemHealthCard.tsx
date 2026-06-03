export interface SystemHealthCardProps {
  name: string
  status: 'healthy' | 'degraded' | 'down' | string
  metricLabel: string
  metricValue: string
  lastCheckedAt: string
}

const STATUS_DOT: Record<string, string> = {
  healthy: '#7cffb2',
  degraded: '#ffb86b',
  down: '#ff7a6b',
}

export default function SystemHealthCard({
  name,
  status,
  metricLabel,
  metricValue,
  lastCheckedAt,
}: SystemHealthCardProps) {
  const dotColor = STATUS_DOT[status] ?? '#6b736d'
  const checkedDate = new Date(lastCheckedAt)
  const checkedStr = checkedDate.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })

  return (
    <div className="rounded-[8px] border border-line bg-bg-2 p-4 flex flex-col gap-3">
      <div className="flex items-center justify-between">
        <span className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3">
          {name}
        </span>
        <span
          className="inline-block h-1.5 w-1.5 rounded-full flex-shrink-0"
          style={{ backgroundColor: dotColor }}
          aria-label={status}
        />
      </div>
      <div>
        <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-ink-4 mb-1">
          {metricLabel}
        </p>
        <p className="font-mono text-[18px] text-ink" style={{ fontFamily: 'Fraunces, serif', fontWeight: 300 }}>
          {metricValue}
        </p>
      </div>
      <p className="font-mono text-[9px] text-ink-4">
        checked {checkedStr}
      </p>
    </div>
  )
}
