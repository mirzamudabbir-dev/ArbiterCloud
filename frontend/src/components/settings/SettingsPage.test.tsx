import { describe, it, expect } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { setupServer } from 'msw/node'
import { handlers } from '@/test/handlers'
import SettingsPage from './SettingsPage'

const server = setupServer(...handlers)
beforeAll(() => server.listen())
afterEach(() => server.resetHandlers())
afterAll(() => server.close())

function renderPage() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <SettingsPage />
      </MemoryRouter>
    </QueryClientProvider>
  )
}

describe('SettingsPage', () => {
  it('renders the current mode from MSW (shadow)', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByText('Operational Mode')).toBeInTheDocument()
    })
    const shadowPills = screen.getAllByText('shadow')
    expect(shadowPills.length).toBeGreaterThan(0)
  })

  it('shows Promote button for shadow mode', async () => {
    renderPage()

    await waitFor(() =>
      expect(screen.getByRole('button', { name: /promote to advisory/i })).toBeInTheDocument()
    )
  })

  it('opens ModePromotionModal when Promote is clicked', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /promote to advisory/i }))
    await user.click(screen.getByRole('button', { name: /promote to advisory/i }))

    const dialog = screen.getByRole('dialog', { name: /promote to advisory/i })
    expect(dialog).toBeInTheDocument()
    expect(screen.getByText(/advisory mode/i)).toBeInTheDocument()
  })

  it('confirm button is disabled until reason is filled', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /promote to advisory/i }))
    await user.click(screen.getByRole('button', { name: /promote to advisory/i }))

    expect(screen.getByRole('button', { name: /confirm promotion/i })).toBeDisabled()
  })

  it('submits mode change and shows success banner', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /promote to advisory/i }))
    await user.click(screen.getByRole('button', { name: /promote to advisory/i }))

    await user.type(screen.getByLabelText(/reason/i), '30-day shadow trial complete.')
    await user.click(screen.getByRole('button', { name: /confirm promotion/i }))

    await waitFor(() => {
      expect(screen.getByRole('status')).toBeInTheDocument()
      expect(screen.getByText(/mode changed to advisory/i)).toBeInTheDocument()
    })
  })

  it('renders API keys section with seed data', async () => {
    renderPage()

    await waitFor(() => {
      expect(screen.getByText('API Keys')).toBeInTheDocument()
      expect(screen.getByText('CI Pipeline')).toBeInTheDocument()
      expect(screen.getByText('Dev Laptop')).toBeInTheDocument()
    })
  })

  it('shows create key inline form when Create API Key is clicked', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /create api key/i }))
    await user.click(screen.getByRole('button', { name: /\+ create api key/i }))

    expect(screen.getByPlaceholderText(/key name/i)).toBeInTheDocument()
  })

  it('shows the one-time key value after creation', async () => {
    const user = userEvent.setup()
    renderPage()

    await waitFor(() => screen.getByRole('button', { name: /\+ create api key/i }))
    await user.click(screen.getByRole('button', { name: /\+ create api key/i }))

    await user.type(screen.getByPlaceholderText(/key name/i), 'My New Key')
    await user.click(screen.getByRole('button', { name: /^create$/i }))

    await waitFor(() => {
      expect(screen.getByText(/copy your new api key/i)).toBeInTheDocument()
      expect(screen.getByRole('button', { name: /copy/i })).toBeInTheDocument()
    })
  })
})
