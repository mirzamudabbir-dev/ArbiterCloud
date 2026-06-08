import { useState } from 'react'
import type { OperationalMode } from '@/types/api'

const MODE_DESCRIPTIONS: Record<OperationalMode, string> = {
  shadow:
    'Observes workloads, generates recommendations, and takes no action. Shows hypothetical savings — "if you had used us, you would have saved $X and Y kg CO₂e."',
  advisory:
    'Surfaces recommendations; the user manually applies them via UI, API, or CI. Full control stays with your team.',
  gated:
    'Auto-applies recommendations within pre-approved policy classes; flags out-of-policy workloads for human approval. An approval queue + automated decisions log is visible at all times.',
  autonomous:
    'Fully automated within policy guardrails. A decision log is available and anomaly alerts fire when variance spikes. Requires high trust and mature policy coverage.',
}

const MODE_LABELS: Record<OperationalMode, string> = {
  shadow:     'Shadow',
  advisory:   'Advisory',
  gated:      'Gated',
  autonomous: 'Autonomous',
}

interface ModePromotionModalProps {
  currentMode: OperationalMode
  targetMode: OperationalMode
  onConfirm: (reason: string) => void
  onCancel: () => void
  isPending: boolean
}

export default function ModePromotionModal({
  currentMode,
  targetMode,
  onConfirm,
  onCancel,
  isPending,
}: ModePromotionModalProps) {
  const [reason, setReason] = useState('')
  const isPromotion = ['shadow', 'advisory', 'gated', 'autonomous'].indexOf(targetMode) >
    ['shadow', 'advisory', 'gated', 'autonomous'].indexOf(currentMode)

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="mode-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ backgroundColor: 'rgba(7,9,8,0.8)' }}
    >
      <div className="w-full max-w-lg overflow-y-auto max-h-[90vh] rounded-lg border border-line bg-bg-2">
        <div className="border-b border-line px-6 py-4">
          <p id="mode-modal-title" className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3">
            [ mode · {isPromotion ? 'promote' : 'demote'} → {MODE_LABELS[targetMode].toLowerCase()} ]
          </p>
        </div>

        <div className="space-y-4 px-6 py-5">
          <div className="rounded border border-line bg-bg-3 p-4">
            <p className="mb-1 font-mono text-[10px] uppercase tracking-[0.1em] text-ink-3">
              {MODE_LABELS[targetMode]}
            </p>
            <p className="font-mono text-[12px] text-ink-2">{MODE_DESCRIPTIONS[targetMode]}</p>
          </div>

          {!isPromotion && (
            <div className="rounded border border-warn/40 bg-warn/5 px-4 py-3">
              <p className="font-mono text-[12px] text-warn">
                Demotion will stop automated actions immediately. Pending approvals will require manual review.
              </p>
            </div>
          )}

          <div>
            <label
              htmlFor="mode-reason"
              className="mb-1 block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3"
            >
              Reason <span className="text-danger">*</span>
            </label>
            <textarea
              id="mode-reason"
              rows={3}
              required
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder={
                isPromotion
                  ? 'e.g. 30-day shadow trial complete; variance <10% across all classes.'
                  : 'e.g. Variance spike detected; reverting pending investigation.'
              }
              className="w-full rounded-[2px] border border-line-2 bg-bg px-3 py-2 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms] resize-none"
            />
          </div>

          <p className="font-mono text-[10px] text-ink-4">
            This action is audited and logged as a ModeChange with your user ID and the reason above.
          </p>
        </div>

        <div className="flex justify-end gap-3 border-t border-line px-6 py-4">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-[2px] border border-line-2 px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink hover:border-line transition-colors duration-[180ms]"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => onConfirm(reason)}
            disabled={isPending || !reason.trim()}
            className="rounded-[6px] bg-accent btn-primary-glow px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50 focus-visible:outline-none"
          >
            {isPending
              ? 'Saving…'
              : isPromotion
                ? 'Confirm Promotion'
                : 'Confirm Demotion'}
          </button>
        </div>
      </div>
    </div>
  )
}
