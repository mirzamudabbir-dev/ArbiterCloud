interface Props {
  region: string
  gco2_per_kwh: number | null
}

function intensityColor(v: number): string {
  if (v < 100) return 'var(--accent)'
  if (v <= 300) return 'var(--warn)'
  return 'var(--danger)'
}

function intensityLabel(v: number): string {
  if (v < 100) return 'Low'
  if (v <= 300) return 'Medium'
  return 'High'
}

export default function IntensityGauge({ region, gco2_per_kwh }: Props) {
  if (gco2_per_kwh === null) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-[3px] border border-line px-2.5 py-0.5 font-mono text-[10px] text-ink-3">
        {region} · —
      </span>
    )
  }

  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-[3px] border border-line-2 px-2.5 py-0.5 font-mono text-[10px]"
      style={{ color: intensityColor(gco2_per_kwh) }}
      title={intensityLabel(gco2_per_kwh)}
    >
      {region} · {gco2_per_kwh.toFixed(0)} gCO₂/kWh
    </span>
  )
}
