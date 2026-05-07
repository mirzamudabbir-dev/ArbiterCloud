import { useQuery } from '@tanstack/react-query'
import { get } from '@/lib/api'

interface ModeResponse {
  mode: 'shadow' | 'advisory' | 'gated' | 'autonomous'
  policy_class_overrides: unknown[]
}

const MODE_LABELS: Record<ModeResponse['mode'], string> = {
  shadow: 'Shadow mode — recommendations are not applied automatically',
  advisory: 'Advisory mode — recommendations require approval',
  gated: 'Gated mode — recommendations auto-apply with policy guard-rails',
  autonomous: 'Autonomous mode — recommendations apply automatically',
}

const MODE_COLORS: Record<ModeResponse['mode'], string> = {
  shadow: 'bg-mode-shadow/10 text-mode-shadow border-mode-shadow/20',
  advisory: 'bg-mode-advisory/10 text-mode-advisory border-mode-advisory/20',
  gated: 'bg-mode-gated/10 text-mode-gated border-mode-gated/20',
  autonomous: 'bg-mode-autonomous/10 text-mode-autonomous border-mode-autonomous/20',
}

export default function ModeBanner() {
  const { data } = useQuery<ModeResponse>({
    queryKey: ['tenant-mode'],
    queryFn: () => get<ModeResponse>('/api/v1/tenants/me/mode'),
  })

  const mode = data?.mode ?? 'shadow'

  return (
    <div
      data-testid="mode-banner"
      className={`flex items-center justify-center border-b px-4 py-1.5 text-xs font-medium ${MODE_COLORS[mode]}`}
    >
      <span className="mr-1.5 inline-block h-1.5 w-1.5 rounded-full bg-current" />
      {MODE_LABELS[mode]}
    </div>
  )
}
