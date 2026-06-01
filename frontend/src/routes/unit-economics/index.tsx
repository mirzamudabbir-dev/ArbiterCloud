import { useState } from 'react'
import MetricManager from './MetricManager'
import AttributionChart from './AttributionChart'
import AttributionTable from './AttributionTable'

export default function UnitEconomicsPage() {
  const [selectedMetricId, setSelectedMetricId] = useState<string | null>(null)

  return (
    <div className="space-y-6">
      <p className="font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">[ unit · economics ]</p>

      <MetricManager />

      <AttributionChart
        selectedMetricId={selectedMetricId}
        onMetricChange={setSelectedMetricId}
      />

      <AttributionTable metricId={selectedMetricId} />
    </div>
  )
}
