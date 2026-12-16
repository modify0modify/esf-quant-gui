import { useState } from 'react'
import type { Ctx } from '../App'
import { D } from '../data'
import { Panel, Chip, Empty, Kpi } from '../components/ui'
import { duration, timestamp } from '../lib/format'

const LOG: { stage: number; line: string; dim?: boolean }[] = [
  { stage: 0, line: '[1/7] Universe and prices' },
  { stage: 0, line: `  ${D.pipeline.candidates} candidates`, dim: true },
  { stage: 1, line: '[2/7] Screen' },
  { stage: 1, line: `  ${D.pipeline.passedGates} passed the gates; ${D.pipeline.shortlisted} shortlisted`, dim: true },
  { stage: 2, line: '  shortlist stability 200 draws at 20% noise', dim: true },
  { stage: 3, line: '[3/7] Estimate mu, Sigma, beta' },
  { stage: 3, line: '  Ledoit-Wolf shrinkage intensity 0.142; 504 daily observations', dim: true },
  { stage: 4, line: '[4/7] Optimise' },
  { stage: 4, line: '  max g: 12 positions, beta 0.50, sleeve error +0.00%', dim: true },
  { stage: 5, line: '[5/7] Trade tickets' },
  { stage: 5, line: '  12 tickets; cash left $1,964', dim: true },
  { stage: 6, line: '[6/7] Risk report' },
  { stage: 6, line: '  20,000 paths, Student-t nu=5; CVaR95 $4,044', dim: true },
  { stage: 7, line: '[7/7] Excel workbook' },
  { stage: 7, line: '  outputs/portfolio_workbook.xlsx', dim: true },
]

const OUTPUTS = [
  ['trade_tickets.csv', '12 rows · 19 cols', 'Order list'],
  ['gate_report.csv', '80 rows · 32 cols', 'Screen'],
  ['shortlist.csv', '30 rows · 34 cols', 'Selection'],
  ['mu_beta.csv', '31 rows · 2 cols', 'Estimates'],
  ['comparison.csv', '6 rows · 13 cols', 'Risk'],
  ['ruin_table.csv', '4 rows · 5 cols', 'Risk'],
  ['historical_risk.csv', '5 rows', 'Risk'],
  ['portfolio_workbook.xlsx', '8 sheets', 'Bundle'],
]

const PREFLIGHT = [
  ['Unit tests', 'pass', '10 of 10 passed on the current config'],
  ['Sleeve targets sum to 1.00', 'pass', '0.40 + 0.45 + 0.15'],
  ['MIN_N × MIN_W ≤ 100%', 'pass', '12 × 2% = 24%'],
  ['Beta band reachable', 'pass', 'Shortlist betas span 0.02 – 1.12'],
  ['config.py backed up', 'warn', 'No backup from today — copy to a .bak before editing'],
]

export default function Pipeline({ ctx }: { ctx: Ctx }) {
  const { run } = ctx
  const [showLog, setShowLog] = useState(true)

  const visibleLog = run.active ? LOG.filter((l) => l.stage <= run.stage) : LOG
  const stages = D.pipeline.stages

  return (
    <div className="view">
      <div className="view__lede">
        <div>
          <h2 className="view__heading">One command, seven stages</h2>
          <p className="view__desc">
            The pipeline runs universe, screen, estimation, optimisation, tickets and risk in order and writes everything to
            <span className="mono"> outputs/</span>. Rebuilding is only needed after a configuration change or at the midpoint.
          </p>
        </div>
        <button className="btn btn--primary" onClick={ctx.startRun} disabled={run.active}>
          {run.active ? 'Running…' : 'Run pipeline'}
        </button>
      </div>

      <div className="grid grid--split">
        <Panel
          title="Run"
          meta={run.active ? `stage ${run.stage + 1} of 7` : timestamp(D.pipeline.lastRun)}
          actions={<Chip tone={run.active ? 'warn' : 'pass'} dot>{run.active ? 'Processing' : 'Complete'}</Chip>}
          flush
          note={
            <span>
              Execution is simulated for this prototype. In the shipped application these stages call <span className="mono">run_all.py</span>;
              nothing is calculated in the browser.
            </span>
          }
        >
          <div className="progress" style={{ margin: 0 }}>
            <i style={{ width: `${(run.active ? run.progress : 1) * 100}%` }} />
          </div>
          <div className="pipeline">
            {stages.map((s: any, i: number) => {
              const state = run.active ? (i < run.stage ? 'done' : i === run.stage ? 'running' : 'queued') : 'done'
              return (
                <div className={`stage ${state === 'running' ? 'stage--running' : ''}`} key={s.id}>
                  <span className="stage__idx">{String(s.id).padStart(2, '0')}</span>
                  <div>
                    <div className="stage__name">
                      {s.label}
                      {state === 'running' && <i className="stage__pulse" aria-hidden="true" />}
                      {state === 'queued' && <Chip tone="plain">Queued</Chip>}
                    </div>
                    <div className="stage__detail">
                      {state === 'queued' ? 'Waiting for the previous stage.' : s.detail}
                    </div>
                  </div>
                  <div className="stage__right">{state === 'queued' ? '—' : duration(s.ms)}</div>
                </div>
              )
            })}
          </div>
        </Panel>

        <div className="stack">
          <Panel title="Pre-flight checks" meta="not yet run" flush note={<span>Gates are re-evaluated on every run; a failed pre-flight check does not block execution.</span>}>
            <div className="alert-list">
              {PREFLIGHT.map(([label, tone, detail]) => (
                <div key={label} className={`alert alert--${tone === 'pass' ? 'info' : 'warn'}`}>
                  <i className="alert__mark" style={tone === 'pass' ? { background: 'var(--pine)' } : undefined} />
                  <span>
                    <b style={{ fontWeight: 500 }}>{label}</b>
                    <span className="mute"> — {detail}</span>
                  </span>
                </div>
              ))}
            </div>
          </Panel>

          <Panel title="Written to outputs" meta="last run" flush>
            <table className="dt dt--compact">
              <thead><tr><th>File</th><th>Shape</th><th>Stage</th></tr></thead>
              <tbody>
                {OUTPUTS.map(([f, shape, stage]) => (
                  <tr key={f}>
                    <td className="is-key">{f}</td>
                    <td className="mute">{shape}</td>
                    <td className="mute" style={{ textAlign: 'right' }}>{stage}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        </div>
      </div>

      <div style={{ marginTop: 16 }} className="grid grid--split-r">
        <Panel title="Run summary" flush>
          <div className="metrics">
            <Kpi k="Candidates" v={D.pipeline.candidates} x="universe entries" />
            <Kpi k="Passed gates" v={D.pipeline.passedGates} x={`${Math.round((D.pipeline.passedGates / D.pipeline.candidates) * 100)}% of universe`} />
            <Kpi k="Positions" v={D.pipeline.positions} x="within 12–18" />
            <Kpi k="Duration" v={duration(D.pipeline.durationMs)} x="warm cache" />
          </div>
          <div className="panel__note">
            <span>Sanity checks from the operations guide: 12–18 positions, sleeves within ±1%, beta inside the band, no blacklisted ticker.</span>
          </div>
        </Panel>

        <Panel
          title="Console"
          meta={run.active ? 'streaming · simulated' : 'last run'}
          actions={<button className="btn btn--sm btn--ghost" onClick={() => setShowLog((v) => !v)}>{showLog ? 'Hide' : 'Show'}</button>}
          flush
        >
          {showLog ? (
            visibleLog.length ? (
              <div className="log" aria-live="polite">
                {visibleLog.map((l, i) => (
                  <div key={i} style={l.dim ? { color: 'var(--ink-3)' } : undefined}>{l.line}</div>
                ))}
                {run.active && <div><span>▍</span></div>}
                {!run.active && <div><b>Files are in outputs/</b></div>}
              </div>
            ) : (
              <Empty title="No output yet" body="Run the pipeline to stream stage output here." />
            )
          ) : (
            <div className="panel__note"><span>Console hidden.</span></div>
          )}
        </Panel>
      </div>
    </div>
  )
}
