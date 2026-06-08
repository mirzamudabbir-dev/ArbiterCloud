import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'

interface ModeResponse {
  mode: 'shadow' | 'advisory' | 'gated' | 'autonomous'
  policy_class_overrides: unknown[]
}

const MODE_LABELS: Record<ModeResponse['mode'], string> = {
  shadow:     'Shadow mode — recommendations are not applied automatically',
  advisory:   'Advisory mode — recommendations require approval',
  gated:      'Gated mode — recommendations auto-apply with policy guard-rails',
  autonomous: 'Autonomous mode — recommendations apply automatically',
}

const MODE_STYLES: Record<ModeResponse['mode'], { dot: string; text: string }> = {
  shadow:     { dot: '#3d433f', text: '#6b736d' },
  advisory:   { dot: '#6b736d', text: '#6b736d' },
  gated:      { dot: '#ffb86b', text: '#ffb86b' },
  autonomous: { dot: '#7cffb2', text: '#7cffb2' },
}

export default function ModeBanner() {
  const { data } = useQuery<ModeResponse>({
    queryKey: ['tenant-mode'],
    queryFn: () => get<ModeResponse>('/api/v1/tenants/me/mode'),
  })

  const mode = data?.mode ?? 'shadow'
  const styles = MODE_STYLES[mode]
  const isAutonomous = mode === 'autonomous'

  return (
    <div
      data-testid="mode-banner"
      className="flex h-9 flex-shrink-0 items-center border-b border-line bg-bg-2 px-5"
      style={isAutonomous ? { animation: 'mode-pulse 4000ms ease-in-out infinite' } : undefined}
    >
      <span
        className="mr-2 inline-block h-1 w-1 rounded-full"
        style={{
          backgroundColor: styles.dot,
          animation: isAutonomous ? 'pulse-dot 1.6s ease-in-out infinite' : undefined,
        }}
      />
      <span
        className="font-mono text-[11px] uppercase tracking-[0.1em]"
        style={{ color: styles.text }}
      >
        {MODE_LABELS[mode]}
      </span>
    </div>
  )
}
