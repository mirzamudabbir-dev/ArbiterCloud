import { useEffect, useRef, useState } from 'react'

interface Props {
  totalSavedKg: number
}

const DURATION_MS = 1200

export default function SavingsTicker({ totalSavedKg }: Props) {
  const [displayed, setDisplayed] = useState(0)
  const rafRef = useRef<number | null>(null)
  const startRef = useRef<number | null>(null)
  const fromRef = useRef(0)

  useEffect(() => {
    const from = fromRef.current
    const to = totalSavedKg

    if (rafRef.current !== null) cancelAnimationFrame(rafRef.current)
    startRef.current = null

    const step = (timestamp: number) => {
      if (startRef.current === null) startRef.current = timestamp
      const elapsed = timestamp - startRef.current
      const progress = Math.min(elapsed / DURATION_MS, 1)
      // ease-out cubic
      const eased = 1 - Math.pow(1 - progress, 3)
      setDisplayed(from + (to - from) * eased)
      if (progress < 1) {
        rafRef.current = requestAnimationFrame(step)
      } else {
        fromRef.current = to
      }
    }

    rafRef.current = requestAnimationFrame(step)
    return () => {
      if (rafRef.current !== null) cancelAnimationFrame(rafRef.current)
    }
  }, [totalSavedKg])

  return (
    <div className="flex flex-col items-center justify-center rounded-xl border border-surface-border bg-surface-raised p-6">
      <p className="mb-1 text-xs font-medium uppercase tracking-widest text-content-muted">
        Cumulative CO₂e Saved
      </p>
      <p className="tabular-nums text-4xl font-bold text-green-400">
        {displayed.toLocaleString('en-US', { maximumFractionDigits: 1 })}
        <span className="ml-1 text-xl font-normal text-content-muted">kg</span>
      </p>
    </div>
  )
}
