import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import PoliciesPage from './PoliciesPage'

vi.mock('@uiw/react-codemirror', () => ({
  default: ({
    value,
    onChange,
  }: {
    value: string
    onChange?: (val: string) => void
  }) => (
    <textarea
      data-testid="yaml-editor"
      value={value}
      onChange={(e) => onChange?.(e.target.value)}
    />
  ),
}))

vi.mock('@codemirror/lang-yaml', () => ({ yaml: () => [] }))

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <PoliciesPage />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('PoliciesPage', () => {
  it('renders the policies list from MSW seed data', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByText('max-carbon-per-request')).toBeInTheDocument()
      expect(screen.getByText('prefer-renewables')).toBeInTheDocument()
    })

    expect(screen.getByRole('table', { name: /policies/i })).toBeInTheDocument()
  })

  it('opens create modal when New Policy is clicked', async () => {
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('button', { name: /\+ new policy/i }))

    expect(screen.getByRole('dialog', { name: /new policy/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/name/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/scope/i)).toBeInTheDocument()
    expect(screen.getByTestId('yaml-editor')).toBeInTheDocument()
  })

  it('save button is disabled until name is filled', async () => {
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('button', { name: /\+ new policy/i }))
    const nameInput = screen.getByLabelText(/name/i)
    await user.clear(nameInput)

    expect(screen.getByRole('button', { name: /save policy/i })).toBeDisabled()
  })

  it('opens edit modal with pre-filled values', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByText('max-carbon-per-request'))

    const firstEditBtn = screen.getAllByRole('button', { name: /edit/i })[0]
    await user.click(firstEditBtn!)

    expect(screen.getByRole('dialog', { name: /edit policy/i })).toBeInTheDocument()
    expect((screen.getByLabelText(/name/i) as HTMLInputElement).value).toBe('max-carbon-per-request')
  })

  it('shows inline delete confirm on first click', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByText('max-carbon-per-request'))

    const deleteBtn = screen.getAllByRole('button', { name: /delete/i })[0]
    await user.click(deleteBtn!)

    expect(screen.getByRole('button', { name: /confirm/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /cancel/i })).toBeInTheDocument()
  })

  it('renders dry-run results panel after dry-run', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByText('max-carbon-per-request'))

    await user.click(screen.getAllByRole('button', { name: /dry run/i })[0]!)

    await waitFor(() => {
      const panel = screen.getByRole('region', { name: /dry-run results/i })
      expect(within(panel).getByText(/matched/i)).toBeInTheDocument()
      expect(within(panel).getByText('14')).toBeInTheDocument()
      expect(within(panel).getByText('3')).toBeInTheDocument()
    })
  })
})
