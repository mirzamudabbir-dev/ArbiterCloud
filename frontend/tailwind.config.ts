import type { Config } from 'tailwindcss'

const config: Config = {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        mono: ['"JetBrains Mono"', 'ui-monospace', 'Menlo', 'monospace'],
        serif: ['Fraunces', '"Times New Roman"', 'serif'],
      },
      colors: {
        /* Arbiter design tokens */
        bg: {
          DEFAULT: 'var(--bg)',
          2: 'var(--bg-2)',
          3: 'var(--bg-3)',
        },
        line: {
          DEFAULT: 'var(--line)',
          2: 'var(--line-2)',
        },
        ink: {
          DEFAULT: 'var(--ink)',
          2: 'var(--ink-2)',
          3: 'var(--ink-3)',
          4: 'var(--ink-4)',
        },
        accent: {
          DEFAULT: 'var(--accent)',
          dim: 'var(--accent-dim)',
          hover: 'var(--color-accent-hover)',
          subtle: 'var(--color-accent-subtle)',
        },
        warn: 'var(--warn)',
        danger: 'var(--danger)',
        /* Legacy token mappings — keep existing components working */
        surface: {
          base: 'var(--color-surface-base)',
          raised: 'var(--color-surface-raised)',
          border: 'var(--color-surface-border)',
        },
        content: {
          primary: 'var(--color-content-primary)',
          muted: 'var(--color-content-muted)',
        },
        mode: {
          shadow: 'var(--color-mode-shadow)',
          advisory: 'var(--color-mode-advisory)',
          gated: 'var(--color-mode-gated)',
          autonomous: 'var(--color-mode-autonomous)',
        },
        status: {
          ok: 'var(--color-status-ok)',
          warn: 'var(--color-status-warn)',
          error: 'var(--color-status-error)',
        },
      },
    },
  },
  plugins: [],
}

export default config
