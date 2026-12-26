import React, { useCallback, useEffect, useState } from 'react'
import ReactDOM from 'react-dom/client'
import './styles/app.css'
import App from './App'
import { api, loadData } from './data'

function BootScreen({ title, body, onRetry }: { title: string; body: string; onRetry?: () => void }) {
  return (
    <div style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', padding: 24 }}>
      <div style={{ maxWidth: 560 }}>
        <div className="lbl" style={{ marginBottom: 8 }}>ESF Quant</div>
        <h1 style={{ fontSize: 22, marginBottom: 10 }}>{title}</h1>
        <p style={{ fontSize: 13, lineHeight: 1.6, color: 'var(--ink-2)', whiteSpace: 'pre-wrap' }}>{body}</p>
        {onRetry && (
          <button className="btn btn--primary" style={{ marginTop: 14 }} onClick={onRetry}>Retry</button>
        )}
      </div>
    </div>
  )
}

function Boot() {
  const [phase, setPhase] = useState<'loading' | 'running' | 'error' | 'ready'>('loading')
  const [err, setErr] = useState('')
  const [stage, setStage] = useState<{ stage: number | null; count: number }>({ stage: null, count: 7 })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    let timer: number | undefined
    const boot = async () => {
      try {
        await loadData()
        if (!cancelled) setPhase('ready')
        return
      } catch (e: any) {
        if (e.status === 503) {
          // Backend is up but has no results yet — inspect the pipeline job.
          try {
            const st = await api('/status')
            if (cancelled) return
            setStage({ stage: st.stage, count: st.stageCount ?? 7 })
            if (st.state === 'error') {
              setErr(st.error || 'The pipeline run failed. See the backend log for details.')
              setPhase('error')
              return
            }
            setPhase('running')
            timer = window.setTimeout(boot, 2000)
            return
          } catch (e2: any) {
            if (cancelled) return
            setErr(e2.message || String(e2))
            setPhase('error')
            return
          }
        }
        if (cancelled) return
        setErr(e.message || String(e))
        setPhase('error')
      }
    }
    setPhase('loading')
    boot()
    return () => {
      cancelled = true
      if (timer) window.clearTimeout(timer)
    }
  }, [attempt])

  const retry = useCallback(() => setAttempt((a) => a + 1), [])

  if (phase === 'ready') return <App />
  if (phase === 'loading') return <BootScreen title="Connecting to the backend…" body="Loading the latest pipeline results from http://127.0.0.1:8000 (proxied through /api)." />
  if (phase === 'running')
    return (
      <BootScreen
        title="Pipeline running…"
        body={`The backend is computing the first run (${stage.stage ? `stage ${stage.stage} of ${stage.count}` : `0 of ${stage.count} stages complete`}). This page will load automatically when it finishes.`}
      />
    )
  return (
    <BootScreen
      title="Backend unavailable"
      body={`${err}\n\nStart the API server in the "The code itself" directory:\n\n    python server.py\n\nIt listens on http://127.0.0.1:8000 by default.`}
      onRetry={retry}
    />
  )
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <Boot />
  </React.StrictMode>,
)
