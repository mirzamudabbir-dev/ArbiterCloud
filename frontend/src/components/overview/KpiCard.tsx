interface KpiCardProps {
  label: string
  value: string | number
  unit?: string
  description?: string
}

export default function KpiCard({ label, value, unit, description }: KpiCardProps) {
  return (
    <div className="rounded border border-line bg-bg-2 px-5 py-4 space-y-2">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">{label}</p>
      <div className="flex items-baseline gap-1.5">
        <span className="font-serif text-[28px] font-light tabular-nums text-ink leading-none">{value}</span>
        {unit && <span className="font-mono text-[11px] text-ink-3">{unit}</span>}
      </div>
      {description && (
        <p className="font-mono text-[11px] text-ink-3">{description}</p>
      )}
    </div>
  )
}
