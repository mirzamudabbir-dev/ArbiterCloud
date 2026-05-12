import { render, screen, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import MetricManager from './MetricManager'
import AttributionTable from './AttributionTable'
import UnitEconomicsPage from './index'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function wrap(ui: React.ReactElement) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>
  )
}

describe('MetricManager', () => {
  it('shows validation error when name is empty on submit', async () => {
    wrap(<MetricManager />)
    // wait for metrics list to load
    await screen.findByText('Define new metric')

    const submitBtn = screen.getByRole('button', { name: /create metric/i })
    fireEvent.click(submitBtn)

    expect(await screen.findByText(/name is required/i)).toBeInTheDocument()
  })

  it('shows validation error when unit is empty on submit', async () => {
    wrap(<MetricManager />)
    await screen.findByText('Define new metric')

    const nameInput = screen.getByLabelText(/name/i)
    fireEvent.change(nameInput, { target: { value: 'my_metric' } })

    const submitBtn = screen.getByRole('button', { name: /create metric/i })
    fireEvent.click(submitBtn)

    expect(await screen.findByText(/unit is required/i)).toBeInTheDocument()
  })

  it('renders existing metrics from the API', async () => {
    wrap(<MetricManager />)
    expect(await screen.findByText('successful_interaction')).toBeInTheDocument()
    expect(await screen.findByText('document_processed')).toBeInTheDocument()
  })
})

describe('AttributionTable', () => {
  it('renders correct column headers when metric is selected', async () => {
    wrap(<AttributionTable metricId="metric-001" />)

    expect(await screen.findByRole('columnheader', { name: /period/i })).toBeInTheDocument()
    expect(await screen.findByRole('columnheader', { name: /total cost/i })).toBeInTheDocument()
    expect(await screen.findByRole('columnheader', { name: /total co₂e/i })).toBeInTheDocument()
    expect(await screen.findByRole('columnheader', { name: /total outcomes/i })).toBeInTheDocument()
    expect(await screen.findByRole('columnheader', { name: /cost\/unit/i })).toBeInTheDocument()
    expect(await screen.findByRole('columnheader', { name: /co₂e\/unit/i })).toBeInTheDocument()
    expect(await screen.findByRole('columnheader', { name: /workloads/i })).toBeInTheDocument()
  })

  it('shows empty state when no metric is selected', () => {
    wrap(<AttributionTable metricId={null} />)
    expect(screen.getByText(/select a metric above/i)).toBeInTheDocument()
  })
})

describe('UnitEconomicsPage metric selection', () => {
  it('selecting a metric in the chart causes the table to fetch attribution data', async () => {
    const user = userEvent.setup()
    wrap(<UnitEconomicsPage />)

    // initial state: table shows the "select a metric" prompt
    expect(screen.getByText(/select a metric above to view attribution data/i)).toBeInTheDocument()

    // wait for the metric dropdown option to appear — confirms query resolved
    await screen.findByRole('option', { name: 'successful_interaction' }, { timeout: 3000 })

    // now options are loaded; select the first metric by value
    const selector = screen.getByRole('combobox', { name: /select metric/i })
    await user.selectOptions(selector, 'metric-001')

    // table should now show attribution column headers
    expect(await screen.findByRole('columnheader', { name: /period/i }, { timeout: 3000 })).toBeInTheDocument()
    expect(screen.queryByText(/select a metric above to view attribution data/i)).not.toBeInTheDocument()
  })
})
