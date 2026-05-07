import { describe, it, expect, vi } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import ReportsPage from './ReportsPage'

vi.mock('recharts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('recharts')>()
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => (
      <div style={{ width: 800, height: 240 }}>{children}</div>
    ),
  }
})

global.ResizeObserver = class {
  observe() {}
  unobserve() {}
  disconnect() {}
}

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <ReportsPage />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('ReportsPage', () => {
  it('renders KPI cards with summary data', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByText('Cost Saved')).toBeInTheDocument()
      expect(screen.getByText('$1,234.56')).toBeInTheDocument()
      expect(screen.getByText('89.3 kg')).toBeInTheDocument()
      expect(screen.getByText('Recommendations Applied')).toBeInTheDocument()
      expect(screen.getByText('12')).toBeInTheDocument()
    })
  })

  it('renders date range inputs and Apply button', () => {
    renderPage()

    expect(screen.getByLabelText(/from/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/to/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /apply/i })).toBeInTheDocument()
  })

  it('re-fetches when Apply is clicked with new dates', async () => {
    const user = userEvent.setup()
    renderPage()

    const fromInput = screen.getByLabelText(/from/i)
    await user.clear(fromInput)
    await user.type(fromInput, '2026-01-01')

    await user.click(screen.getByRole('button', { name: /apply/i }))

    await waitFor(() => {
      expect(screen.getByText('$1,234.56')).toBeInTheDocument()
    })
  })

  it('renders export buttons', async () => {
    renderPage()

    await waitFor(() => screen.getByText('Cost Saved'))

    expect(screen.getByRole('button', { name: /export csv/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /export pdf/i })).toBeInTheDocument()
  })

  it('shows generating spinner after export click, then download link', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /export csv/i }))

    await user.click(screen.getByRole('button', { name: /export csv/i }))

    await waitFor(() => {
      expect(screen.getByText(/generating csv/i)).toBeInTheDocument()
    })

    await waitFor(
      () => {
        expect(screen.getByRole('link', { name: /download csv/i })).toBeInTheDocument()
      },
      { timeout: 6000 }
    )
  })
})
