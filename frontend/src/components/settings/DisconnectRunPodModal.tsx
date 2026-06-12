interface DisconnectRunPodModalProps {
  onConfirm: () => void
  onCancel: () => void
  isPending: boolean
}

export default function DisconnectRunPodModal({
  onConfirm,
  onCancel,
  isPending,
}: DisconnectRunPodModalProps) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="disconnect-runpod-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      style={{ backgroundColor: 'rgba(7,9,8,0.8)' }}
    >
      <div className="w-full max-w-lg overflow-y-auto max-h-[90vh] rounded-lg border border-line bg-bg-2">
        <div className="border-b border-line px-6 py-4">
          <p id="disconnect-runpod-modal-title" className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3">
            [ connected · accounts → disconnect runpod ]
          </p>
        </div>

        <div className="space-y-4 px-6 py-5">
          <div className="rounded border border-warn/40 bg-warn/5 px-4 py-3">
            <p className="font-mono text-[12px] text-warn">
              Disconnecting will stop pod syncing immediately. Existing workload history and
              recommendations are kept, but new pods won't be detected until you reconnect.
            </p>
          </div>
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
            onClick={onConfirm}
            disabled={isPending}
            className="rounded-[2px] border border-danger/40 px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-danger hover:bg-danger/[0.08] transition-colors duration-[180ms] disabled:opacity-50"
          >
            {isPending ? 'Disconnecting…' : 'Disconnect'}
          </button>
        </div>
      </div>
    </div>
  )
}
