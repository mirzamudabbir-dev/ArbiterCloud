import { useEffect, useRef, useState } from 'react'

export interface SelectOption {
  value: string
  label: string
}

export interface SelectProps {
  id?: string
  value: string
  onChange: (value: string) => void
  options: SelectOption[]
  className?: string
  'aria-label'?: string
}

export default function Select({
  id,
  value,
  onChange,
  options,
  className = '',
  'aria-label': ariaLabel,
}: SelectProps) {
  const [open, setOpen] = useState(false)
  const [focused, setFocused] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  const selected = options.find((o) => o.value === value)

  useEffect(() => {
    function onOutside(e: MouseEvent) {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        setOpen(false)
        setFocused(false)
      }
    }
    document.addEventListener('mousedown', onOutside)
    return () => document.removeEventListener('mousedown', onOutside)
  }, [])

  function handleKeyDown(e: React.KeyboardEvent) {
    if (e.key === 'Escape') { setOpen(false); return }
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setOpen((o) => !o); return }
    if (!open) return
    const idx = options.findIndex((o) => o.value === value)
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      const next = options[idx + 1]
      if (next) onChange(next.value)
    }
    if (e.key === 'ArrowUp') {
      e.preventDefault()
      const prev = options[idx - 1]
      if (prev) onChange(prev.value)
    }
  }

  return (
    <div
      ref={ref}
      className={`relative cursor-pointer ${className}`}
      style={focused ? { borderColor: 'var(--ink-3)' } : undefined}
    >
      <button
        id={id}
        type="button"
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        onKeyDown={handleKeyDown}
        onFocus={() => setFocused(true)}
        onBlur={() => { if (!open) setFocused(false) }}
        className="flex h-full w-full items-center justify-between gap-2 focus:outline-none"
      >
        <span className="truncate">{selected?.label ?? ''}</span>
        <svg
          width="10" height="6" viewBox="0 0 10 6" fill="none"
          className={`flex-shrink-0 text-ink-4 transition-transform duration-[120ms] ${open ? 'rotate-180' : ''}`}
          aria-hidden="true"
        >
          <path d="M1 1L5 5L9 1" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>

      {open && (
        <ul
          role="listbox"
          className="absolute left-0 top-[calc(100%+3px)] z-50 min-w-full overflow-hidden rounded-[2px] border border-line-2 bg-bg-2 py-1"
          style={{ boxShadow: '0 8px 24px rgba(0,0,0,0.6)' }}
        >
          {options.map((opt) => (
            <li
              key={opt.value}
              role="option"
              aria-selected={opt.value === value}
              onMouseDown={(e) => {
                e.preventDefault()
                onChange(opt.value)
                setOpen(false)
              }}
              className={`cursor-pointer whitespace-nowrap px-3 py-2 font-mono text-[12px] transition-colors duration-[80ms] ${
                opt.value === value
                  ? 'bg-accent/5 text-accent'
                  : 'text-ink-3 hover:bg-bg-3 hover:text-ink'
              }`}
            >
              {opt.label}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
