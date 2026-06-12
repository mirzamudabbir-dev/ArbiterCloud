import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import ConnectRunPod from './ConnectRunPod'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => { server.resetHandlers(); localStorage.clear() })
afterAll(() => server.close())

function renderConnectRunPod() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={['/onboarding/connect-runpod']}>
        <Routes>
          <Route path="/onboarding/connect-runpod" element={<ConnectRunPod />} />
          <Route path="/workloads" element={<div>Workloads page</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('ConnectRunPod', () => {
  it('shows a validation error when the API key is empty', async () => {
    renderConnectRunPod()
    await userEvent.click(screen.getByRole('button', { name: /connect runpod/i }))
    expect(await screen.findByText(/api key is required/i)).toBeInTheDocument()
  })

  it('navigates to /workloads on successful connect', async () => {
    renderConnectRunPod()
    await userEvent.type(screen.getByLabelText(/runpod api key/i), 'rp-test-key')
    await userEvent.click(screen.getByRole('button', { name: /connect runpod/i }))
    expect(await screen.findByText(/workloads page/i)).toBeInTheDocument()
  })

  it('navigates to /workloads when "Skip for now" is clicked', async () => {
    renderConnectRunPod()
    await userEvent.click(screen.getByRole('button', { name: /skip for now/i }))
    expect(await screen.findByText(/workloads page/i)).toBeInTheDocument()
  })

  it('shows an error message when the connect request fails', async () => {
    server.use(
      http.post('/api/v1/integrations/runpod/connect', () =>
        HttpResponse.json(
          { type: 'about:blank', title: 'Bad Request', status: 400, detail: 'Invalid RunPod API key', code: 'invalid_key' },
          { status: 400 }
        )
      )
    )
    renderConnectRunPod()
    await userEvent.type(screen.getByLabelText(/runpod api key/i), 'bad-key')
    await userEvent.click(screen.getByRole('button', { name: /connect runpod/i }))
    expect(await screen.findByRole('alert')).toHaveTextContent(/invalid runpod api key/i)
  })
})
