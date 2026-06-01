import { useEffect, useState } from 'react'
import CodeMirror from '@uiw/react-codemirror'
import { yaml } from '@codemirror/lang-yaml'
import type { Policy } from '@/types/api'
import Select from '@/components/shared/Select'

const SCOPES = ['all', 'inference', 'training', 'fine_tuning', 'eval_experiment', 'background_inference']

const DEFAULT_YAML = `- name: my_policy
  scope: inference
  hard_limit:
    metric: gco2e_per_request
    operator: "<="
    value: 80
`

const INPUT_CLS = 'w-full h-9 rounded-[2px] border border-line-2 bg-bg px-3 font-mono text-[13px] text-ink placeholder:text-ink-4 focus:border-ink-3 focus:outline-none transition-colors duration-[120ms]'

interface PolicyEditorProps {
  initial?: Policy
  onSave: (data: { name: string; scope: string; yaml_content: string }) => void
  onCancel: () => void
  isSaving: boolean
}

export default function PolicyEditor({ initial, onSave, onCancel, isSaving }: PolicyEditorProps) {
  const [name, setName] = useState(initial?.name ?? '')
  const [scope, setScope] = useState(initial?.scope ?? 'all')
  const [yamlContent, setYamlContent] = useState(initial?.yaml_content ?? DEFAULT_YAML)

  useEffect(() => {
    if (initial) {
      setName(initial.name)
      setScope(initial.scope)
      setYamlContent(initial.yaml_content)
    }
  }, [initial])

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    onSave({ name, scope, yaml_content: yamlContent })
  }

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="policy-editor-title"
      className="fixed inset-0 z-50 flex items-center justify-center"
      style={{ backgroundColor: 'rgba(7,9,8,0.8)' }}
    >
      <div className="w-full max-w-2xl rounded border border-line bg-bg-2">
        <div className="flex items-center justify-between border-b border-line px-6 py-4">
          <p id="policy-editor-title" className="font-mono text-[10px] uppercase tracking-[0.18em] text-ink-3">
            [ policy · {initial ? 'edit' : 'new'} ]
          </p>
          <button
            type="button"
            onClick={onCancel}
            aria-label="Close"
            className="font-mono text-[12px] text-ink-4 hover:text-ink-3 transition-colors duration-[120ms]"
          >
            ✕
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 px-6 py-5">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="policy-name" className="mb-1 block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3">
                Name
              </label>
              <input
                id="policy-name"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className={INPUT_CLS}
                placeholder="e.g. max-carbon-inference"
              />
            </div>
            <div>
              <label htmlFor="policy-scope" className="mb-1 block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3">
                Scope
              </label>
              <Select
                id="policy-scope"
                value={scope}
                onChange={setScope}
                options={SCOPES.map((s) => ({ value: s, label: s }))}
                className={INPUT_CLS}
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block font-mono text-[11px] uppercase tracking-[0.08em] text-ink-3">
              Policy YAML
            </label>
            <div className="overflow-hidden rounded-[2px] border border-line-2 text-sm">
              <CodeMirror
                value={yamlContent}
                height="220px"
                extensions={[yaml()]}
                onChange={setYamlContent}
                theme="dark"
                basicSetup={{ lineNumbers: true, foldGutter: false }}
              />
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-1">
            <button
              type="button"
              onClick={onCancel}
              className="rounded-[2px] border border-line-2 px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-ink-3 hover:text-ink hover:border-line transition-colors duration-[180ms]"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving || !name.trim()}
              className="rounded-[6px] bg-accent px-4 py-2 font-mono text-[12px] uppercase tracking-[0.04em] text-[#062014] hover:bg-accent-dim transition-colors duration-[180ms] disabled:opacity-50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-accent"
            >
              {isSaving ? 'Saving…' : 'Save Policy'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
