import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'

describe('App', () => {
  beforeEach(() => {
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the EscapeWatch title', () => {
    vi.mocked(fetch).mockResolvedValue(new Response(null, { status: 200 }))
    render(<App />)
    expect(screen.getByRole('heading', { name: 'EscapeWatch' })).toBeInTheDocument()
  })

  it('shows Connected when the backend health check succeeds', async () => {
    vi.mocked(fetch).mockResolvedValue(new Response(null, { status: 200 }))
    render(<App />)
    await waitFor(() => expect(screen.getByText('Connected')).toBeInTheDocument())
  })

  it('shows Disconnected when the backend health check fails', async () => {
    vi.mocked(fetch).mockRejectedValue(new Error('network error'))
    render(<App />)
    await waitFor(() => expect(screen.getByText('Disconnected')).toBeInTheDocument())
  })
})
