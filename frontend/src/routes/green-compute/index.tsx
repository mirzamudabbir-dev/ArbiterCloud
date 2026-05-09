import { useCallback, useState } from 'react'
import { useCarbonSSE, type CarbonSSEEvent } from '@/lib/sse'
import CarbonSummaryPanel from './CarbonSummaryPanel'
import GridIntensityMap from './GridIntensityMap'
import WorkloadCarbonTable from './WorkloadCarbonTable'
import SavingsTicker from './SavingsTicker'

export default function GreenComputePage() {
  const [liveUpdates, setLiveUpdates] = useState<Map<string, CarbonSSEEvent>>(new Map())
  const [totalSavedKg, setTotalSavedKg] = useState(0)

  const handleSSEMessage = useCallback((event: CarbonSSEEvent) => {
    setLiveUpdates((prev) => {
      const next = new Map(prev)
      next.set(event.region, event)
      return next
    })
  }, [])

  useCarbonSSE(handleSSEMessage)

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <CarbonSummaryPanel onSavingsKg={setTotalSavedKg} />
        </div>
        <SavingsTicker totalSavedKg={totalSavedKg} />
      </div>

      <GridIntensityMap liveUpdates={liveUpdates} />

      <WorkloadCarbonTable />
    </div>
  )
}
