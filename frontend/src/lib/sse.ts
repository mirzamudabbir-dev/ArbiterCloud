import { useEffect, useRef } from 'react'

export interface CarbonSSEEvent {
  region: string
  gco2_per_kwh: number
  source: string
  at: string
}

export function useCarbonSSE(
  onMessage: (event: CarbonSSEEvent) => void,
  enabled: boolean = true,
): void {
  // Stable ref so EventSource isn't recreated when onMessage identity changes
  const onMessageRef = useRef(onMessage)
  useEffect(() => {
    onMessageRef.current = onMessage
  })

  useEffect(() => {
    if (!enabled) return
    const token = localStorage.getItem('access_token') ?? ''
    const es = new EventSource(`/api/v1/sse/carbon?token=${encodeURIComponent(token)}`)
    es.onmessage = (e: MessageEvent) => {
      onMessageRef.current(JSON.parse(e.data as string) as CarbonSSEEvent)
    }
    es.onerror = () => {
      es.close()
    }
    return () => {
      es.close()
    }
  }, [enabled])
}
