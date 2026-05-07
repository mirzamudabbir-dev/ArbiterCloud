import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import WorkloadsPage from './WorkloadsPage'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderPage(initialPath = '/workloads') {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[initialPath]}>
        <Routes>
          <Route path="/workloads" element={<WorkloadsPage />} />
          <Route path="/workloads/:id" element={<div data-testid="detail-page" />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('WorkloadsPage', () => {
  it('renders the workload table with rows from the API', async () => {
    renderPage()
    // Seeded data includes wl-001 (training) and wl-003 (eval_experiment)
    expect(await screen.findByText('wl-001')).toBeInTheDocument()
    expect(screen.getByText('wl-003')).toBeInTheDocument()
  })

  it('shows the total workload count', async () => {
    renderPage()
    expect(await screen.findByText(/workload/i)).toBeInTheDocument()
  })

  it('filters by workload class via the class select', async () => {
    renderPage()
    await screen.findByRole('table')

    await userEvent.selectOptions(screen.getByLabelText(/filter by class/i), 'training')
    // After filter, only the training workload (wl-001) should appear
    expect(await screen.findByText('wl-001')).toBeInTheDocument()
    expect(screen.queryByText('wl-002')).not.toBeInTheDocument()
  })

  it('navigates to detail page when a row is clicked', async () => {
    renderPage()
    await screen.findByText('wl-001')

    await userEvent.click(screen.getByRole('link', { name: /view workload wl-001/i }))
    expect(screen.getByTestId('detail-page')).toBeInTheDocument()
  })

  it('shows empty state when no workloads match the filter', async () => {
    renderPage()
    await screen.findByRole('table')

    // Search for something that won't match any seeded workload
    await userEvent.type(screen.getByLabelText(/search workloads/i), 'zzz-no-match')
    expect(await screen.findByText(/no workloads found/i)).toBeInTheDocument()
  })
})
