import { useState } from 'react'

interface Stage {
  label: string
  sub: string
  info: string
  metric: string
}

const STAGES: Stage[] = [
  {
    label: 'WORKLOAD',
    sub: 'latency_critical_inference',
    info: 'Entry point for all AI work. Carries workload class, SLA tier, source data location, and hardware hints. Arbiter validates constraints before queuing for profiling.',
    metric: 'entry point',
  },
  {
    label: 'PROFILER',
    sub: 'confidence · baseline',
    info: 'Measures gCO₂e/req, cost/req, and latency p99 against the naive-default baseline. If confidence falls below the tenant threshold, a DataRequest is returned — never a Recommendation.',
    metric: 'conf: 0.91',
  },
  {
    label: 'OPTIMIZER',
    sub: 'hardware · region · precision',
    info: 'Scores every (hardware × region × time × precision) tuple within policy bounds. Egress cost and data residency are hard constraints, not preferences. Returns a ranked Recommendation.',
    metric: 'H100 · fp16',
  },
  {
    label: 'ROUTER',
    sub: '→ lowest carbon window',
    info: 'Selects the greenest execution window within SLA. Queries live grid carbon intensity per region and routes to the lowest gCO₂e/kWh slot at the scheduled time.',
    metric: 'us-east-1',
  },
  {
    label: 'VALIDATOR',
    sub: 'variance tracking',
    info: 'Computes (actual − predicted) / predicted per metric after execution. Rolling 30-day variance drives confidence decay. Always visible — never gated behind a flag or paid tier.',
    metric: 'Δ −2.1%',
  },
]

function HorizontalConnector({ index }: { index: number }) {
  const delay = index * 0.6
  return (
    <div className="flex flex-shrink-0 items-start justify-center pt-[30px]" style={{ width: '56px' }}>
      <svg viewBox="0 0 56 16" width="56" height="16" overflow="visible">
        <line
          x1="2" y1="8" x2="50" y2="8"
          stroke="var(--line-2)"
          strokeWidth="1"
          strokeDasharray="5 4"
          style={{
            animation: 'arbFlowDash 0.7s linear infinite',
            animationDelay: `${-(delay * 0.7).toFixed(2)}s`,
          }}
        />
        <polygon points="50,8 44,5 44,11" fill="var(--line-2)" />
        <circle r="3" fill="#7cffb2">
          <animateMotion
            path="M 2,8 L 46,8"
            dur="2.4s"
            repeatCount="indefinite"
            begin={`${delay}s`}
          />
        </circle>
        <circle r="3" fill="#7cffb2" opacity="0.4">
          <animateMotion
            path="M 2,8 L 46,8"
            dur="2.4s"
            repeatCount="indefinite"
            begin={`${(delay + 1.2).toFixed(1)}s`}
          />
        </circle>
      </svg>
    </div>
  )
}

function VerticalConnector({ index }: { index: number }) {
  const delay = index * 0.6
  return (
    <div className="flex justify-center" style={{ height: '28px' }}>
      <svg viewBox="0 0 16 28" width="16" height="28" overflow="visible">
        <line
          x1="8" y1="2" x2="8" y2="24"
          stroke="var(--line-2)"
          strokeWidth="1"
          strokeDasharray="4 3"
          style={{
            animation: 'arbFlowDashV 0.7s linear infinite',
            animationDelay: `${-(delay * 0.7).toFixed(2)}s`,
          }}
        />
        <polygon points="8,24 5,18 11,18" fill="var(--line-2)" />
        <circle r="2.5" fill="#7cffb2">
          <animateMotion
            path="M 8,2 L 8,20"
            dur="2.4s"
            repeatCount="indefinite"
            begin={`${delay}s`}
          />
        </circle>
      </svg>
    </div>
  )
}

interface StageCardProps {
  stage: Stage
  active: boolean
  onMouseEnter: () => void
  onMouseLeave: () => void
  onTap: () => void
}

function StageCard({ stage, active, onMouseEnter, onMouseLeave, onTap }: StageCardProps) {
  return (
    <div
      className="rounded border cursor-default select-none transition-all duration-[250ms]"
      style={{
        borderColor: active ? 'rgba(124,255,178,0.35)' : 'var(--line)',
        backgroundColor: 'var(--bg-3)',
        boxShadow: active ? '0 0 24px rgba(124,255,178,0.06)' : 'none',
      }}
      onMouseEnter={onMouseEnter}
      onMouseLeave={onMouseLeave}
      onTouchEnd={(e) => { e.preventDefault(); onTap() }}
    >
      <div className="px-3 pt-3 pb-2">
        <p
          className="font-mono text-[9px] uppercase tracking-[0.16em] transition-colors duration-[200ms]"
          style={{ color: active ? 'var(--accent)' : 'var(--ink-3)' }}
        >
          {stage.label}
        </p>
        <p className="mt-1 font-mono text-[8px] leading-tight text-ink-4">{stage.sub}</p>
      </div>
      <div
        className="overflow-hidden transition-all duration-[250ms] ease-in-out"
        style={{ maxHeight: active ? '200px' : '0px' }}
      >
        <div className="px-3 pb-3 space-y-2">
          <div className="border-t border-line pt-2">
            <p className="font-mono text-[9px] leading-relaxed text-ink-3">{stage.info}</p>
          </div>
          <span
            className="inline-block rounded-[2px] border border-line-2 px-1.5 py-0.5 font-mono text-[8px] uppercase tracking-[0.1em]"
            style={{ color: 'var(--accent)' }}
          >
            {stage.metric}
          </span>
        </div>
      </div>
    </div>
  )
}

export default function PipelineDiagram() {
  const [hovered, setHovered] = useState<number | null>(null)

  return (
    <div className="rounded-lg border border-line bg-bg-2 p-4 sm:p-5">
      <style>{`
        @keyframes arbFlowDash {
          from { stroke-dashoffset: 18; }
          to   { stroke-dashoffset: 0;  }
        }
        @keyframes arbFlowDashV {
          from { stroke-dashoffset: 14; }
          to   { stroke-dashoffset: 0;  }
        }
      `}</style>

      <p className="mb-4 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
        [ optimization · pipeline ]
      </p>

      {/* Mobile: vertical stack */}
      <div className="flex flex-col md:hidden">
        {STAGES.map((stage, i) => (
          <div key={stage.label}>
            <StageCard
              stage={stage}
              active={hovered === i}
              onMouseEnter={() => setHovered(i)}
              onMouseLeave={() => setHovered(null)}
              onTap={() => setHovered(hovered === i ? null : i)}
            />
            {i < STAGES.length - 1 && <VerticalConnector index={i} />}
          </div>
        ))}
      </div>

      {/* Tablet/desktop: horizontal layout */}
      <div className="hidden md:flex items-start">
        {STAGES.map((stage, i) => (
          <div key={stage.label} className="flex items-start flex-1 min-w-0">
            <div className="flex-1 min-w-0">
              <StageCard
                stage={stage}
                active={hovered === i}
                onMouseEnter={() => setHovered(i)}
                onMouseLeave={() => setHovered(null)}
                onTap={() => setHovered(hovered === i ? null : i)}
              />
            </div>
            {i < STAGES.length - 1 && <HorizontalConnector index={i} />}
          </div>
        ))}
      </div>
    </div>
  )
}
