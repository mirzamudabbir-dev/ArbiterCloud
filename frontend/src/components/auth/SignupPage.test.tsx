import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import SignupPage from './SignupPage'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => { server.resetHandlers(); localStorage.clear() })
afterAll(() => server.close())

function renderSignup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <SignupPage />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('SignupPage', () => {
  it('renders all required fields', () => {
    renderSignup()
    expect(screen.getByRole('radio', { name: /organization/i })).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: /individual/i })).toBeInTheDocument()
    expect(screen.getByLabelText(/organisation name/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/email/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/password/i)).toBeInTheDocument()
  })

  it('stores token after successful signup', async () => {
    renderSignup()
    await userEvent.type(screen.getByLabelText(/organisation name/i), 'Acme Corp')
    await userEvent.type(screen.getByLabelText(/email/i), 'admin@acme.com')
    await userEvent.type(screen.getByLabelText(/password/i), 'securepassword')
    await userEvent.click(screen.getByRole('button', { name: /create account/i }))
    expect(localStorage.getItem('access_token')).toBe('test-access-token')
  })

  it('shows error when email already registered', async () => {
    server.use(
      http.post('/api/v1/auth/register', () =>
        HttpResponse.json(
          { type: 'about:blank', title: 'Forbidden', status: 403, detail: 'Email already registered', code: 'email_taken' },
          { status: 403 }
        )
      )
    )
    renderSignup()
    await userEvent.type(screen.getByLabelText(/organisation name/i), 'Acme Corp')
    await userEvent.type(screen.getByLabelText(/email/i), 'existing@acme.com')
    await userEvent.type(screen.getByLabelText(/password/i), 'securepassword')
    await userEvent.click(screen.getByRole('button', { name: /create account/i }))
    expect(await screen.findByRole('alert')).toBeInTheDocument()
  })

  it('hides organisation name and submits account_type when individual is selected', async () => {
    let capturedBody: Record<string, unknown> | undefined
    server.use(
      http.post('/api/v1/auth/register', async ({ request }) => {
        capturedBody = (await request.json()) as Record<string, unknown>
        return HttpResponse.json(
          {
            access_token: 'test-access-token',
            refresh_token: 'test-refresh-token',
            user_id: 'user-uuid',
            tenant_id: 'tenant-uuid',
            role: 'admin',
          },
          { status: 201 }
        )
      })
    )
    renderSignup()
    await userEvent.click(screen.getByRole('radio', { name: /individual/i }))
    expect(screen.queryByLabelText(/organisation name/i)).not.toBeInTheDocument()

    await userEvent.type(screen.getByLabelText(/email/i), 'solo@example.com')
    await userEvent.type(screen.getByLabelText(/password/i), 'securepassword')
    await userEvent.click(screen.getByRole('button', { name: /create account/i }))

    expect(localStorage.getItem('access_token')).toBe('test-access-token')
    expect(capturedBody?.['account_type']).toBe('individual')
  })
})
