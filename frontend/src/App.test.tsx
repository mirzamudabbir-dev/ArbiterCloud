import { render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import App from './App'

const server = setupServer(
  http.get('/healthz', () => HttpResponse.json({ status: 'ok' }))
)

beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderApp() {
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  })
  return render(
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  )
}

describe('App', () => {
  it('shows api status ok when healthy', async () => {
    renderApp()
    expect(await screen.findByText('ok')).toBeInTheDocument()
  })

  it('shows error when api is down', async () => {
    server.use(
      http.get('/healthz', () => HttpResponse.error())
    )
    renderApp()
    expect(await screen.findByText('error')).toBeInTheDocument()
  })
})
