import { useCallback, useEffect, useRef, useState } from 'react'
import { Shell, ROUTES, RouteId } from './components/Shell'
import { Toasts, Toast } from './components/ui'
import Overview from './pages/Overview'
import Pipeline from './pages/Pipeline'
import Universe from './pages/Universe'
import Portfolio from './pages/Portfolio'
import Tickets from './pages/Tickets'
import Risk from './pages/Risk'
import Monitor from './pages/Monitor'
import Configuration from './pages/Configuration'
import { D, api, loadData } from './data'
import ErrorBoundary from './components/ErrorBoundary'
import { duration } from './lib/format'

export type RunState = {
  active: boolean
  stage: number
  stageCount: number
  progress: number
  done: boolean
  startedAt: number | null
  error: string | null
  log: string[]
}
export type Ctx = {
  navigate: (r: RouteId) => void
  toast: (tag: string, text: string, tone?: 'warn') => void
  run: RunState
  startRun: (refresh?: boolean) => void
  objective: string
  setObjective: (o: string) => void
  reload: () => Promise<void>
}

const routeFromHash = (): RouteId => {
  const h = location.hash.replace('#/', '').replace('#', '')
  return (ROUTES.find((r) => r.id === h)?.id ?? 'overview') as RouteId
}

export default function App() {
  const [route, setRoute] = useState<RouteId>(routeFromHash)
  const [version, setVersion] = useState(0)
  const [toasts, setToasts] = useState<Toast[]>([])
  const [objective, setObjective] = useState<string>(() => D.comparison?.[0]?.name ?? 'CHOSEN (max growth g)')
  const [run, setRun] = useState<RunState>({
    active: false,
    stage: D.pipeline?.stages?.length ?? 7,
    stageCount: D.pipeline?.stages?.length ?? 7,
    progress: 1,
    done: true,
    startedAt: null,
    error: null,
    log: D.pipeline?.log ?? [],
  })
  const pollRef = useRef<number | null>(null)
  const objectiveRef = useRef(objective)
  objectiveRef.current = objective

  const navigate = useCallback((r: RouteId) => {
    setRoute(r)
    if (location.hash !== `#/${r}`) history.pushState(null, '', `#/${r}`)
    document.getElementById('main')?.scrollTo({ top: 0, behavior: 'auto' })
  }, [])

  useEffect(() => {
    const onPop = () => setRoute(routeFromHash())
    window.addEventListener('popstate', onPop)
    window.addEventListener('hashchange', onPop)
    if (!location.hash) history.replaceState(null, '', '#/overview')
    return () => {
      window.removeEventListener('popstate', onPop)
      window.removeEventListener('hashchange', onPop)
    }
  }, [])

  const toast = useCallback((tag: string, text: string, tone?: 'warn') => {
    setToasts((t) => [...t.slice(-2), { id: Date.now() + Math.random(), tag, text, tone }])
  }, [])

  const reload = useCallback(async () => {
    try {
      await loadData()
      if (!D.comparison?.some((c: any) => c.name === objectiveRef.current)) {
        setObjective(D.comparison?.[0]?.name ?? 'CHOSEN (max growth g)')
      }
      setRun((r) => ({ ...r }))
      setVersion((v) => v + 1)
    } catch (e: any) {
      toast('Reload failed', e.message || String(e), 'warn')
    }
  }, [toast])

  const poll = useCallback(async () => {
    try {
      const st = await api('/status')
      if (st.state === 'running') {
        const stageCount = st.stageCount ?? 7
        setRun((r) => ({
          ...r, active: true, stage: st.stage ?? 0, stageCount,
          progress: (st.stage ?? 0) / stageCount, log: st.log ?? [],
        }))
        pollRef.current = window.setTimeout(poll, 1200)
        return
      }
      if (st.state === 'done') {
        setRun((r) => ({
          ...r, active: false, stage: st.stageCount ?? r.stageCount,
          stageCount: st.stageCount ?? r.stageCount, progress: 1, done: true,
          log: st.log ?? r.log, error: null,
        }))
        await reload()
        toast('Run complete', `Pipeline finished in ${duration(st.durationMs ?? 0)}. Results reloaded from the backend.`)
        return
      }
      if (st.state === 'error') {
        setRun((r) => ({ ...r, active: false, done: false, error: st.error || 'Pipeline failed', log: st.log ?? r.log }))
        toast('Pipeline failed', st.error || 'The pipeline run failed. See the pipeline console.', 'warn')
        return
      }
      setRun((r) => ({ ...r, active: false }))
    } catch (e: any) {
      setRun((r) => ({ ...r, active: false, error: e.message || String(e) }))
      toast('Backend unreachable', e.message || String(e), 'warn')
    }
  }, [reload, toast])

  const startRun = useCallback((refresh = false) => {
    navigate('pipeline')
    if (run.active) return
    setRun({ active: true, stage: 0, stageCount: 7, progress: 0, done: false, startedAt: Date.now(), error: null, log: [] })
    api('/pipeline/run', { method: 'POST', body: JSON.stringify({ refresh }) })
      .then(() => { pollRef.current = window.setTimeout(poll, 600) })
      .catch((e: any) => {
        if (e.status === 409) {
          pollRef.current = window.setTimeout(poll, 600)
          return
        }
        setRun((r) => ({ ...r, active: false, error: e.message || String(e) }))
        toast('Pipeline failed to start', e.message || String(e), 'warn')
      })
  }, [navigate, poll, run.active, toast])

  useEffect(() => () => {
    if (pollRef.current) window.clearTimeout(pollRef.current)
  }, [])

  const ctx: Ctx = { navigate, toast, run, startRun, objective, setObjective, reload }
  const alerts = (D.monitor?.alerts ?? []).filter((a: any) => a.level === 'warn').length

  return (
    <>
      <Shell
        route={route}
        onNavigate={navigate}
        running={run.active}
        onRun={() => startRun(false)}
        alerts={alerts}
        runError={run.error}
      >
        <ErrorBoundary key={`${route}-${version}`} page={route}>
          {route === 'overview' && <Overview ctx={ctx} />}
          {route === 'pipeline' && <Pipeline ctx={ctx} />}
          {route === 'universe' && <Universe ctx={ctx} />}
          {route === 'portfolio' && <Portfolio ctx={ctx} />}
          {route === 'tickets' && <Tickets ctx={ctx} />}
          {route === 'risk' && <Risk ctx={ctx} />}
          {route === 'monitor' && <Monitor ctx={ctx} />}
          {route === 'config' && <Configuration ctx={ctx} />}
        </ErrorBoundary>
      </Shell>
      <Toasts items={toasts} onDismiss={(id) => setToasts((t) => t.filter((x) => x.id !== id))} />
    </>
  )
}
