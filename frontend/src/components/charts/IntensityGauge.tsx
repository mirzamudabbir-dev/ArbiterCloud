interface Props {
  region: string
  gco2_per_kwh: number | null
}

function intensityClass(v: number): string {
  if (v < 100) return 'bg-green-800 text-green-100'
  if (v <= 300) return 'bg-yellow-700 text-yellow-100'
  return 'bg-red-700 text-red-100'
}

function intensityLabel(v: number): string {
  if (v < 100) return 'Low'
  if (v <= 300) return 'Medium'
  return 'High'
}

export default function IntensityGauge({ region, gco2_per_kwh }: Props) {
  if (gco2_per_kwh === null) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-surface-raised px-2.5 py-0.5 text-xs font-medium text-content-muted">
        {region} · —
      </span>
    )
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${intensityClass(gco2_per_kwh)}`}
      title={intensityLabel(gco2_per_kwh)}
    >
      {region} · {gco2_per_kwh.toFixed(0)} gCO₂/kWh
    </span>
  )
}
