import { useEffect, useState } from 'react'
import CodeMirror from '@uiw/react-codemirror'
import { yaml } from '@codemirror/lang-yaml'
import type { Policy } from '@/types/api'

const SCOPES = ['all', 'inference', 'training', 'fine_tuning', 'eval_experiment', 'background_inference']

const DEFAULT_YAML = `- name: my_policy
  scope: inference
  hard_limit:
    metric: gco2e_per_request
    operator: "<="
    value: 80
`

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
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50"
    >
      <div className="w-full max-w-2xl rounded-xl bg-white shadow-2xl dark:bg-gray-900">
        <div className="flex items-center justify-between border-b border-gray-200 px-6 py-4 dark:border-gray-700">
          <h2 id="policy-editor-title" className="text-base font-semibold text-gray-900 dark:text-gray-100">
            {initial ? 'Edit Policy' : 'New Policy'}
          </h2>
          <button
            type="button"
            onClick={onCancel}
            aria-label="Close"
            className="text-gray-400 hover:text-gray-600 dark:hover:text-gray-300"
          >
            ✕
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5 px-6 py-5">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="policy-name" className="mb-1 block text-sm font-medium text-gray-700 dark:text-gray-300">
                Name
              </label>
              <input
                id="policy-name"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
                placeholder="e.g. max-carbon-inference"
              />
            </div>
            <div>
              <label htmlFor="policy-scope" className="mb-1 block text-sm font-medium text-gray-700 dark:text-gray-300">
                Scope
              </label>
              <select
                id="policy-scope"
                value={scope}
                onChange={(e) => setScope(e.target.value)}
                className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 dark:border-gray-600 dark:bg-gray-800 dark:text-gray-100"
              >
                {SCOPES.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-sm font-medium text-gray-700 dark:text-gray-300">
              Policy YAML
            </label>
            <div className="overflow-hidden rounded-md border border-gray-300 text-sm dark:border-gray-600">
              <CodeMirror
                value={yamlContent}
                height="220px"
                extensions={[yaml()]}
                onChange={setYamlContent}
                theme="light"
                basicSetup={{ lineNumbers: true, foldGutter: false }}
              />
            </div>
          </div>

          <div className="flex justify-end gap-3 pt-1">
            <button
              type="button"
              onClick={onCancel}
              className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSaving || !name.trim()}
              className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {isSaving ? 'Saving…' : 'Save Policy'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
