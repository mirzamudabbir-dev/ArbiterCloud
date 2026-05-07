import { render, screen } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import AppLayout from './AppLayout'

const server = setupServer(
  http.get('/api/v1/tenants/me/mode', () => HttpResponse.json({ mode: 'shadow', policy_class_overrides: [] }))
)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderLayout() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<div>Page content</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('AppLayout', () => {
  it('renders mode banner', async () => {
    renderLayout()
    expect(await screen.findByTestId('mode-banner')).toBeInTheDocument()
  })

  it('renders sidebar navigation', () => {
    renderLayout()
    expect(screen.getByRole('navigation')).toBeInTheDocument()
  })

  it('renders child page content via Outlet', async () => {
    renderLayout()
    expect(await screen.findByText('Page content')).toBeInTheDocument()
  })
})
