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
  shadow: 'Shadow',
  advisory: 'Advisory',
  gated: 'Gated',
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
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
    >
      <div className="w-full max-w-lg rounded-xl bg-white shadow-2xl dark:bg-gray-900">
        <div className="border-b border-gray-200 px-6 py-4 dark:border-gray-700">
          <h2 id="mode-modal-title" className="text-base font-semibold text-gray-900 dark:text-gray-100">
            {isPromotion ? 'Promote' : 'Demote'} to {MODE_LABELS[targetMode]} Mode?
          </h2>
        </div>

        <div className="space-y-4 px-6 py-5">
          <div className="rounded-lg bg-gray-50 p-4 text-sm dark:bg-gray-800">
            <p className="mb-1 text-xs font-semibold uppercase tracking-wider text-gray-500 dark:text-gray-400">
              {MODE_LABELS[targetMode]}
            </p>
            <p className="text-gray-700 dark:text-gray-300">{MODE_DESCRIPTIONS[targetMode]}</p>
          </div>

          {!isPromotion && (
            <div className="rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800 dark:border-amber-700 dark:bg-amber-950 dark:text-amber-200">
              Demotion will stop automated actions immediately. Pending approvals will require manual review.
            </div>
          )}

          <div>
            <label
              htmlFor="mode-reason"
              className="mb-1 block text-sm font-medium text-gray-700 dark:text-gray-300"
            >
              Reason <span className="text-red-500">*</span>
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
              className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
            />
          </div>

          <p className="text-xs text-gray-400">
            This action is audited and logged as a ModeChange with your user ID and the reason above.
          </p>
        </div>

        <div className="flex justify-end gap-3 border-t border-gray-200 px-6 py-4 dark:border-gray-700">
          <button
            type="button"
            onClick={onCancel}
            className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-800"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={() => onConfirm(reason)}
            disabled={isPending || !reason.trim()}
            className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {isPending
              ? 'Saving…'
              : isPromotion
                ? `Confirm Promotion`
                : `Confirm Demotion`}
          </button>
        </div>
      </div>
    </div>
  )
}
