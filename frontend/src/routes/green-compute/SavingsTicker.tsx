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
    <div className="flex flex-col items-center justify-center rounded-lg border border-line bg-bg-2 p-6">
      <p className="mb-3 font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3">
        Cumulative CO₂e Saved
      </p>
      <p className="tabular-nums font-serif text-[42px] font-light leading-none" style={{ color: 'var(--accent)' }}>
        {displayed.toLocaleString('en-US', { maximumFractionDigits: 1 })}
      </p>
      <p className="mt-1 font-mono text-[11px] text-ink-3">kg</p>
    </div>
  )
}
