import { useState } from 'react'
import type { Ctx } from '../App'
import { D } from '../data'
import { Panel, Chip, Empty, Kpi } from '../components/ui'
import { duration, timestamp } from '../lib/format'

export default function Pipeline({ ctx }: { ctx: Ctx }) {
  const { run } = ctx
  const [showLog, setShowLog] = useState(true)

  const p = D.pipeline
  const stages: any[] = p.stages ?? []
  const labels = stages.length ? stages : Array.from({ length: 7 }, (_, i) => ({ id: i + 1, label: `Stage ${i + 1}` }))
  const logLines: string[] = run.active && run.log.length ? run.log : (p.log ?? [])
  const failed = !!run.error && !run.active
  const stageCount = run.active ? run.stageCount : labels.length
  const doneCount = run.active ? run.stage : labels.length

  return (
    <div className="view">
      <div className="view__lede">
        <div>
          <h2 className="view__heading">One command, seven stages</h2>
          <p className="view__desc">
            The backend runs universe, screen, estimation, optimisation, tickets and risk in order (the same code as
            <span className="mono"> run_all.py</span>) and writes everything to
            <span className="mono"> outputs/</span>. Results are served to this interface when the run completes.
          </p>
        </div>
        <div className="row">
          <button className="btn" onClick={() => ctx.startRun(true)} disabled={run.active} title="Force a fresh download of prices and fundamentals">
            {run.active ? 'Running…' : 'Run with fresh data'}
          </button>
          <button className="btn btn--primary" onClick={() => ctx.startRun(false)} disabled={run.active}>
            {run.active ? 'Running…' : 'Run pipeline'}
          </button>
        </div>
      </div>

      <div className="grid grid--split">
        <Panel
          title="Run"
          meta={run.active ? `stage ${Math.min(doneCount + 1, stageCount)} of ${stageCount}` : timestamp(p.lastRun)}
          actions={
            <Chip tone={run.active ? 'warn' : failed ? 'fail' : 'pass'} dot>
              {run.active ? 'Processing' : failed ? 'Failed' : 'Complete'}
            </Chip>
          }
          flush
          note={
            <span>
              Stages run in the Python backend on cached market data; <b>Run with fresh data</b> forces new downloads
              from the data providers and re-fetches fundamentals.
            </span>
          }
        >
          <div className="progress" style={{ margin: 0 }}>
            <i style={{ width: `${(run.active ? doneCount / Math.max(stageCount, 1) : 1) * 100}%` }} />
          </div>
          {failed && (
            <div className="alert alert--bad" style={{ margin: '10px 14px 0' }}>
              <i className="alert__mark" />
              <span><b style={{ fontWeight: 500 }}>Run failed</b> — {run.error}</span>
            </div>
          )}
          <div className="pipeline">
            {labels.map((s: any, i: number) => {
              const state = run.active ? (i < run.stage ? 'done' : i === run.stage ? 'running' : 'queued') : failed ? (i === 0 ? 'queued' : 'queued') : 'done'
              const saved = stages[i]
              return (
                <div className={`stage ${state === 'running' ? 'stage--running' : ''}`} key={s.id ?? i}>
                  <span className="stage__idx">{String(s.id ?? i + 1).padStart(2, '0')}</span>
                  <div>
                    <div className="stage__name">
                      {s.label}
                      {state === 'running' && <i className="stage__pulse" aria-hidden="true" />}
                      {state === 'queued' && <Chip tone="plain">Queued</Chip>}
                    </div>
                    <div className="stage__detail">
                      {state === 'queued'
                        ? 'Waiting for the previous stage.'
                        : state === 'running'
                          ? 'Processing…'
                          : saved?.detail ?? ''}
                    </div>
                  </div>
                  <div className="stage__right">
                    {state === 'queued' || state === 'running' ? '—' : saved ? duration(saved.ms) : ''}
                  </div>
                </div>
              )
            })}
          </div>
        </Panel>

        <div className="stack">
          <Panel
            title="Pre-flight checks"
            meta="from the last run"
            flush
            note={<span>Computed by the backend from the configuration and the downloaded data; a failed check is reported but does not block execution.</span>}
          >
            <div className="alert-list">
              {(p.preflight ?? []).map((c: any) => (
                <div key={c.label} className={`alert alert--${c.ok ? 'info' : 'warn'}`}>
                  <i className="alert__mark" style={c.ok ? { background: 'var(--pine)' } : undefined} />
                  <span>
                    <b style={{ fontWeight: 500 }}>{c.label}</b>
                    <span className="mute"> — {c.detail}</span>
                  </span>
                </div>
              ))}
            </div>
          </Panel>

          <Panel title="Written to outputs" meta="last run" flush>
            <table className="dt dt--compact">
              <thead><tr><th>File</th><th>Shape</th><th>Stage</th></tr></thead>
              <tbody>
                {(p.outputs ?? []).map((o: any) => (
                  <tr key={o.file}>
                    <td className="is-key">{o.file}</td>
                    <td className="mute">{o.shape}</td>
                    <td className="mute" style={{ textAlign: 'right' }}>{o.stage}</td>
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
            <Kpi k="Candidates" v={p.candidates} x="universe entries" />
            <Kpi k="Passed gates" v={p.passedGates} x={`${Math.round((p.passedGates / Math.max(p.candidates, 1)) * 100)}% of universe`} />
            <Kpi k="Positions" v={p.positions} x={`within ${D.mandate.minN}–${D.mandate.maxN}`} />
            <Kpi k="Duration" v={duration(p.durationMs)} x={p.dataRefresh ? 'fresh download' : 'cached symbols'} />
          </div>
          <div className="panel__note">
            <span>
              Universe {p.candidates} · passed {p.passedGates} · shortlisted {p.shortlisted} · positions {p.positions}.
              Last price bar {D.meta.lastBar} from {D.meta.priceProvider}.
            </span>
          </div>
        </Panel>

        <Panel
          title="Console"
          meta={run.active ? 'streaming from backend' : 'last run'}
          actions={<button className="btn btn--sm btn--ghost" onClick={() => setShowLog((v) => !v)}>{showLog ? 'Hide' : 'Show'}</button>}
          flush
        >
          {showLog ? (
            logLines.length ? (
              <div className="log" aria-live="polite">
                {logLines.map((l, i) => (
                  <div key={i} style={l.startsWith('  ') ? { color: 'var(--ink-3)' } : undefined}>{l}</div>
                ))}
                {run.active && <div><span>▍</span></div>}
                {!run.active && !failed && <div><b>Files are in outputs/</b></div>}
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
