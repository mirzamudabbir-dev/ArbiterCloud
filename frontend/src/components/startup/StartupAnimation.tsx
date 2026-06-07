import { useEffect } from 'react'

export interface StartupAnimationProps {
  onComplete: () => void
}

const TOTAL_DURATION_MS = 2800

export default function StartupAnimation({ onComplete }: StartupAnimationProps) {
  useEffect(() => {
    const id = setTimeout(onComplete, TOTAL_DURATION_MS)
    return () => clearTimeout(id)
  }, [onComplete])

  return (
    <div
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 9999,
        background: '#070908',
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: '24px',
        animation: 'arbFadeOut 400ms ease-in 2400ms both',
      }}
    >
      {/* Compass mark — fade + scale in */}
      <div
        style={{
          width: 120,
          height: 120,
          animation: 'arbFadeIn 600ms ease-out 0ms both',
        }}
      >
        <svg
          xmlns="http://www.w3.org/2000/svg"
          viewBox="0 0 32 32"
          fill="none"
          width="120"
          height="120"
          aria-hidden="true"
        >
          {/* Static ring and ticks */}
          <circle cx="16" cy="16" r="14" stroke="#E8EEE9" strokeWidth="1" opacity="0.45" />
          <rect x="15.25" y="2" width="1.5" height="3.5" rx="0.5" fill="#7CFFB2" />
          <rect x="26.5" y="15.25" width="3.5" height="1.5" rx="0.5" fill="#E8EEE9" opacity="0.35" />
          <rect x="15.25" y="26.5" width="1.5" height="3.5" rx="0.5" fill="#E8EEE9" opacity="0.35" />
          <rect x="2" y="15.25" width="3.5" height="1.5" rx="0.5" fill="#E8EEE9" opacity="0.35" />
          {/* Needle group — rotates on sweep */}
          <g
            style={{
              transformOrigin: '16px 16px',
              animation: 'arbNeedleSweep 1000ms cubic-bezier(0.4,0,0.2,1) 600ms both',
            }}
          >
            <path d="M16 6.5 L17.4 15.8 L16 14.2 L14.6 15.8 Z" fill="#E8EEE9" />
            <path d="M16 25.5 L17.4 16.2 L16 17.8 L14.6 16.2 Z" fill="#E8EEE9" opacity="0.3" />
          </g>
          {/* Center pivot — on top of needle */}
          <circle cx="16" cy="16" r="1.8" fill="#7CFFB2" />
          <circle cx="16" cy="16" r="0.7" fill="#062014" />
        </svg>
      </div>

      {/* Wordmark */}
      <div
        style={{
          fontFamily: "'Fraunces', serif",
          fontWeight: 300,
          fontSize: 32,
          letterSpacing: '-0.02em',
          color: '#e8eee9',
          animation: 'arbOpacityIn 400ms ease-out 800ms both',
        }}
      >
        ARBITER
      </div>

      {/* Corner brackets */}
      <Corner position="top-left" delay={1600} />
      <Corner position="top-right" delay={1680} />
      <Corner position="bottom-left" delay={1760} />
      <Corner position="bottom-right" delay={1840} />
    </div>
  )
}

interface CornerProps {
  position: 'top-left' | 'top-right' | 'bottom-left' | 'bottom-right'
  delay: number
}

function Corner({ position, delay }: CornerProps) {
  const isTop = position.startsWith('top')
  const isLeft = position.endsWith('left')

  const edgeV = isTop ? { top: 60 } : { bottom: 60 }
  const edgeH = isLeft ? { left: 60 } : { right: 60 }

  const hBar: React.CSSProperties = {
    position: 'absolute',
    ...edgeV,
    ...edgeH,
    height: 2,
    width: 0,
    background: '#7CFFB2',
    animation: `arbBracketH 80ms ease-out ${delay}ms both`,
  }

  const vBar: React.CSSProperties = {
    position: 'absolute',
    ...edgeV,
    ...edgeH,
    width: 2,
    height: 0,
    background: '#7CFFB2',
    animation: `arbBracketV 80ms ease-out ${delay}ms both`,
  }

  return (
    <>
      <div style={hBar} />
      <div style={vBar} />
    </>
  )
}
