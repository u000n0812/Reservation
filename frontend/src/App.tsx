import { useEffect, useState } from 'react'
import './App.css'

const BACKEND_URL =
  (import.meta.env.VITE_BACKEND_URL as string | undefined) ?? 'http://127.0.0.1:8000'

type BackendStatus = 'checking' | 'connected' | 'disconnected'

function App() {
  const [status, setStatus] = useState<BackendStatus>('checking')

  useEffect(() => {
    let cancelled = false

    async function checkBackend() {
      try {
        const response = await fetch(`${BACKEND_URL}/health`)
        if (!cancelled) {
          setStatus(response.ok ? 'connected' : 'disconnected')
        }
      } catch {
        if (!cancelled) {
          setStatus('disconnected')
        }
      }
    }

    checkBackend()

    return () => {
      cancelled = true
    }
  }, [])

  const statusLabel: Record<BackendStatus, string> = {
    checking: 'Checking...',
    connected: 'Connected',
    disconnected: 'Disconnected',
  }

  return (
    <main className="app">
      <h1>EscapeWatch</h1>
      <p className="backend-status" data-status={status}>
        <span className="backend-status__label">Backend:</span>{' '}
        <span className="backend-status__value">{statusLabel[status]}</span>
      </p>
    </main>
  )
}

export default App
