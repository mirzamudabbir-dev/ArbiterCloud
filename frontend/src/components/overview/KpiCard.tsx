interface KpiCardProps {
  label: string
  value: string | number
  unit?: string
  description?: string
}

export default function KpiCard({ label, value, unit, description }: KpiCardProps) {
  return (
    <div className="rounded-lg border border-surface-border bg-surface-raised p-5 space-y-1">
      <p className="text-xs font-medium uppercase tracking-wide text-content-muted">{label}</p>
      <div className="flex items-baseline gap-1.5">
        <span className="text-2xl font-semibold tabular-nums text-content-primary">{value}</span>
        {unit && <span className="text-sm text-content-muted">{unit}</span>}
      </div>
      {description && <p className="text-xs text-content-muted">{description}</p>}
    </div>
  )
}
