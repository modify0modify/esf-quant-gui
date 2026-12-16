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
import { D } from './data'
import ErrorBoundary from './components/ErrorBoundary'

export type RunState = { active: boolean; stage: number; progress: number; done: boolean; startedAt: number | null }
export type Ctx = {
  navigate: (r: RouteId) => void
  toast: (tag: string, text: string, tone?: 'warn') => void
  run: RunState
  startRun: () => void
  objective: string
  setObjective: (o: string) => void
}

const routeFromHash = (): RouteId => {
  const h = location.hash.replace('#/', '').replace('#', '')
  return (ROUTES.find((r) => r.id === h)?.id ?? 'overview') as RouteId
}

export default function App() {
  const [route, setRoute] = useState<RouteId>(routeFromHash)
  const [toasts, setToasts] = useState<Toast[]>([])
  const [objective, setObjective] = useState('CHOSEN (max growth g)')
  const [run, setRun] = useState<RunState>({ active: false, stage: 0, progress: 0, done: true, startedAt: null })
  const timers = useRef<number[]>([])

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

  const startRun = useCallback(() => {
    timers.current.forEach(clearTimeout)
    timers.current = []
    navigate('pipeline')
    setRun({ active: true, stage: 0, progress: 0, done: false, startedAt: Date.now() })
    const stages = D.pipeline.stages.length
    for (let i = 0; i < stages; i++) {
      timers.current.push(
        window.setTimeout(() => setRun((r) => (r.active ? { ...r, stage: i, progress: (i + 0.15) / stages } : r)), i * 520),
      )
    }
    timers.current.push(
      window.setTimeout(() => {
        setRun({ active: false, stage: stages, progress: 1, done: true, startedAt: Date.now() })
        toast('Run complete', 'Simulated pipeline finished in 184 s. Interface only — no models executed.')
      }, stages * 520 + 420),
    )
  }, [navigate, toast])

  useEffect(() => () => timers.current.forEach(clearTimeout), [])

  const ctx: Ctx = { navigate, toast, run, startRun, objective, setObjective }
  const alerts = D.monitor.alerts.filter((a: any) => a.level === 'warn').length

  return (
    <>
      <Shell
  route={route}
  onNavigate={navigate}
  running={run.active}
  onRun={startRun}
  alerts={alerts}
>
  <ErrorBoundary key={route} page={route}>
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
