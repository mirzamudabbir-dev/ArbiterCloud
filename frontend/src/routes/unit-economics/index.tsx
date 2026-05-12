import { useState } from 'react'
import MetricManager from './MetricManager'
import AttributionChart from './AttributionChart'
import AttributionTable from './AttributionTable'

export default function UnitEconomicsPage() {
  const [selectedMetricId, setSelectedMetricId] = useState<string | null>(null)

  return (
    <div className="space-y-6">
      <h2 className="text-lg font-semibold text-gray-900 dark:text-gray-100">Unit Economics</h2>

      <MetricManager />

      <AttributionChart
        selectedMetricId={selectedMetricId}
        onMetricChange={setSelectedMetricId}
      />

      <AttributionTable metricId={selectedMetricId} />
    </div>
  )
}
