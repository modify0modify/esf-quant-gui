import { ReactNode } from 'react'
import { D } from '../data'
import { money, pct, signedPct, timestamp } from '../lib/format'
import { Chip } from './ui'
import { SLEEVE_COLOR, SLEEVE_LABEL } from './charts'

export type RouteId =
  | 'overview' | 'pipeline' | 'universe' | 'portfolio' | 'tickets' | 'risk' | 'monitor' | 'config'

export const ROUTES: { id: RouteId; label: string; group: string; title: string; crumb: string }[] = [
  { id: 'overview', label: 'Overview', group: 'Workbench', title: 'Overview', crumb: 'Workbench' },
  { id: 'pipeline', label: 'Pipeline run', group: 'Workbench', title: 'Pipeline run', crumb: 'Workbench' },
  { id: 'universe', label: 'Universe & screen', group: 'Workbench', title: 'Universe & screen', crumb: 'Workbench' },
  { id: 'portfolio', label: 'Construction', group: 'Workbench', title: 'Portfolio construction', crumb: 'Workbench' },
  { id: 'tickets', label: 'Trade tickets', group: 'Workbench', title: 'Trade tickets', crumb: 'Workbench' },
  { id: 'risk', label: 'Risk & scenarios', group: 'Analysis', title: 'Risk & scenarios', crumb: 'Analysis' },
  { id: 'monitor', label: 'Daily monitor', group: 'Analysis', title: 'Daily monitor', crumb: 'Analysis' },
  { id: 'config', label: 'Configuration', group: 'Configure', title: 'Configuration', crumb: 'Configure' },
]

function navCount(id: RouteId): string {
  const p = D.pipeline
  const m = D.monitor
  switch (id) {
    case 'universe': return p ? `${p.passedGates}/${p.candidates}` : ''
    case 'portfolio': return p ? String(p.positions) : ''
    case 'tickets': return D.tickets ? String(D.tickets.length) : ''
    case 'monitor': return m ? String(m.alerts.filter((a: any) => a.level === 'warn').length) : ''
    default: return ''
  }
}

export function Shell({
  route, onNavigate, children, running, onRun, alerts, runError,
}: {
  route: RouteId
  onNavigate: (r: RouteId) => void
  children: ReactNode
  running: boolean
  onRun: () => void
  alerts: number
  runError?: string | null
}) {
  const current = ROUTES.find((r) => r.id === route)!
  const groups = [...new Set(ROUTES.map((r) => r.group))]
  const targets = D.mandate.sleeveTarget as Record<string, number>
  const actual = (D.monitor?.sleeveActual ?? {}) as Record<string, number>

  return (
    <div className="app">
      <aside className="rail">
        <div className="brand">
          <span className="brand__mark" aria-hidden="true"><span /></span>
          <div>
            <div className="brand__name">ESF Quant</div>
            <span className="brand__sub">Portfolio workbench</span>
          </div>
        </div>

        <nav className="nav" aria-label="Workspaces">
          {groups.map((g) => (
            <div className="nav__group" key={g}>
              <div className="nav__grouphead">{g}</div>
              {ROUTES.filter((r) => r.group === g).map((r) => (
                <button
                  key={r.id}
                  className="nav__item"
                  aria-current={route === r.id ? 'page' : undefined}
                  onClick={() => onNavigate(r.id)}
                >
                  <span>{r.label}</span>
                  <span>{navCount(r.id)}</span>
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className="rail__foot">
          <div className="rail__meta"><span>WINDOW</span><span>{D.mandate.start} → {D.mandate.end}</span></div>
          <div className="rail__meta"><span>HORIZON</span><span>{D.mandate.horizonDays} trading days</span></div>
          <div className="rail__meta"><span>CAPITAL</span><span>{money(D.mandate.capital, 0)}</span></div>
        </div>
      </aside>

      <header className="head">
        <div className="head__id">
          <h1 className="head__title">{current.title}</h1>
          <span className="head__crumb">{current.crumb} / {current.label}</span>
        </div>
        <div className="head__actions">
          {runError
            ? <Chip tone="fail" dot>Last run failed</Chip>
            : <Chip tone="live" dot>{D.meta.label}</Chip>}
          <button className="btn btn--primary" onClick={onRun} disabled={running}>
            {running ? 'Running…' : 'Run pipeline'}
          </button>
        </div>
      </header>

      <div className="band" aria-label="Mandate status">
        <span className="band__label lbl">Mandate</span>
        <div className="band__sleeves">
          {(['defensive', 'core', 'thematic'] as const).map((k) => {
            const a = actual[k] ?? 0
            const t = targets[k] ?? 0
            const drift = a - t
            const place = Math.max(t, a)
            return (
              <button
                key={k} className="sleeve" onClick={() => onNavigate('portfolio')}
                title={`${SLEEVE_LABEL[k]}: ${pct(a, 2)} actual against ${pct(t, 0)} target. Drift ${signedPct(drift, 2)}.`}
              >
                <span className="sleeve__bar">
                  <span className="sleeve__fill" style={{ width: `${place > 0 ? Math.min(100, (a / place) * 100) : 0}%`, background: SLEEVE_COLOR[k] }} />
                  <span className="sleeve__target" style={{ left: `${place > 0 ? (t / place) * 100 : 0}%` }} />
                </span>
                <span className="sleeve__name">{SLEEVE_LABEL[k]}</span>
                <span className="sleeve__val">{pct(a, 1)}</span>
                <span className={`sleeve__drift ${Math.abs(drift) > D.mandate.driftBand ? 'neg' : 'mute'}`}>
                  {signedPct(drift, 1)}
                </span>
              </button>
            )
          })}
        </div>
        <div className="band__tail">
          <div className="band__stat"><span className="lbl">Beta</span><b>{D.monitor ? D.monitor.beta.toFixed(2) : '—'}</b>
            <span className="lbl" style={{ letterSpacing: '0.04em' }}>{D.mandate.betaLo.toFixed(2)}–{D.mandate.betaHi.toFixed(2)}</span>
          </div>
          <div className="band__stat"><span className="lbl">Cash</span><b>{money(D.monitor?.cash ?? null, 0)}</b></div>
          <div className="band__stat"><span className="lbl">Alerts</span><b className={alerts ? 'neg' : ''}>{String(alerts).padStart(2, '0')}</b></div>
        </div>
      </div>

      <main className="main" id="main">{children}</main>

      <footer className="foot">
        <span><i className="foot__dot" />{D.meta.label}</span>
        <span>Last bar {D.meta.lastBar} · retrieved {timestamp(D.meta.retrieval)}</span>
        <span className="foot__spacer">{D.meta.priceProvider}</span>
        <span>Seed {D.riskParams.seed} · {D.mandate.tradingDays} trading days / yr</span>
      </footer>
    </div>
  )
}
