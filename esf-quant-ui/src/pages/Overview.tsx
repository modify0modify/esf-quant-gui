import { useState } from 'react'
import type { Ctx } from '../App'
import { D } from '../data'
import { Panel, Kpi, Seg, Chip, Empty } from '../components/ui'
import { NavChart, SleeveStrip, SLEEVE_COLOR, SLEEVE_LABEL } from '../components/charts'
import { money, pct, signedPct, signedMoney, timestamp, duration, num } from '../lib/format'

export default function Overview({ ctx }: { ctx: Ctx }) {
  const [range, setRange] = useState<'5' | '10' | '34'>('34')
  const m = D.monitor
  if (!m) {
    return (
      <div className="view">
        <Panel title="Portfolio value">
          <Empty
            title="Monitor data unavailable"
            body={D.monitorError || 'The monitor has not produced a snapshot yet. Open the Daily monitor workspace and refresh.'}
            action={<button className="btn btn--sm" onClick={() => ctx.navigate('monitor')}>Open monitor</button>}
          />
        </Panel>
      </div>
    )
  }
  const chosen = D.comparison[0]
  const nav = D.navSeries
  const total = m.value + m.cash
  const pnl = total - D.mandate.capital
  const checks = D.tickets.filter((t: any) => t.checks)

  return (
    <div className="view">
      <div className="grid grid--split">
        {/* ---------------- position */}
        <Panel
          title="Portfolio value"
          meta={`as of ${m.asOf}`}
          actions={
            <Seg
              value={range} onChange={setRange} label="Range"
              options={[{ value: '5', label: '1W' }, { value: '10', label: '2W' }, { value: '34', label: 'All' }]}
            />
          }
          flush
        >
          <div style={{ padding: '14px 14px 4px' }}>
            <div className="hero">
              <div className="hero__figure">
                <span className="hero__value">{money(total, 0)}</span>
                <span className={`hero__delta ${pnl >= 0 ? 'pos' : 'neg'}`}>
                  {pnl >= 0 ? '▲' : '▼'} {signedMoney(pnl, 0)} · {signedPct(total / D.mandate.capital - 1, 2)}
                </span>
              </div>
              <div className="hero__meta">
                <span className="lbl">Against capital {money(D.mandate.capital)}</span>
                <span className="hero__note">
                  Holdings {money(m.value, 0)} plus cash {money(m.cash, 0)}. Dashed line is the naive 60% SPY / 40% defensive reference.
                </span>
              </div>
            </div>
          </div>
          <div style={{ padding: '6px 6px 2px 0' }}>
            <NavChart points={nav} range={Number(range)} />
          </div>
          <div className="legend" style={{ paddingBottom: 10 }}>
            <span className="legend__item"><i className="legend__swatch legend__swatch--line" style={{ background: 'var(--pine)' }} />Portfolio</span>
            <span className="legend__item"><i className="legend__swatch legend__swatch--line" style={{ background: 'var(--ink-3)' }} />Naive 60/40</span>
          </div>
          <div className="kpi-line">
            <Kpi k="Expected return" v={pct(chosen.mu, 2)} x="annualised μ" />
            <Kpi k="Volatility" v={pct(chosen.vol, 2)} x="annualised σ" />
            <Kpi k="Growth g" v={pct(chosen.g, 2)} x="μ − σ²/2" tone="pos" />
            <Kpi k="Sharpe" v={num(chosen.sharpe, 2)} x={`RF ${pct(D.mandate.rf, 2)}`} />
            <Kpi k={`${D.mandate.horizonDays}-day CVaR95`} v={money(chosen.cvar95)} x={`Student-t, ν = ${D.riskParams.tDof}`} tone="neg" />
          </div>
        </Panel>

        {/* ---------------- attention */}
        <div className="stack">
          <Panel title="Needs attention" meta={`${m.alerts.length + checks.length} items`} flush>
            <div className="alert-list">
              {m.alerts.map((a: any, i: number) => (
                <div key={i} className={`alert alert--${a.level}`}>
                  <i className="alert__mark" />
                  <span>{a.text}</span>
                </div>
              ))}
              {checks.map((t: any) => (
                <div key={t.ticker} className="alert alert--warn">
                  <i className="alert__mark" />
                  <span>
                    <b className="tick">{t.ticker}</b> — {t.checks.toLowerCase().replace(/^./, (c: string) => c.toUpperCase())} before trading.
                  </span>
                </div>
              ))}
            </div>
            <div className="panel__note" style={{ justifyContent: 'space-between' }}>
              <span>From the daily monitor and ticket checks.</span>
              <button className="btn btn--sm" onClick={() => ctx.navigate('monitor')}>Open monitor</button>
            </div>
          </Panel>

          <Panel title="Last pipeline run" meta={timestamp(D.pipeline.lastRun)} flush>
            <div className="metrics">
              <Metricish k="Candidates" v={D.pipeline.candidates} />
              <Metricish k="Passed gates" v={D.pipeline.passedGates} />
              <Metricish k="Shortlisted" v={D.pipeline.shortlisted} />
              <Metricish k="Positions" v={D.pipeline.positions} />
            </div>
            <div className="panel__note" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
              <span>Completed in {duration(D.pipeline.durationMs)} · last bar {D.meta.lastBar}</span>
              <button className="btn btn--sm" onClick={() => ctx.navigate('pipeline')}>View run</button>
            </div>
          </Panel>
        </div>
      </div>

      {/* ---------------- composition */}
      <div className="grid grid--split" style={{ marginTop: 16 }}>
        <Panel title="Sleeve composition" meta="actual vs IPS target" note={
          <span>Ticks on the bar mark the 40 / 45 / 15 targets. Rebalance when any sleeve drifts beyond ±{pct(D.mandate.driftBand, 0)}.</span>
        }>
          <SleeveStrip values={m.sleeveActual} targets={D.mandate.sleeveTarget} />
          <table className="dt dt--compact" style={{ marginTop: 12 }}>
            <thead>
              <tr>
                <th>Sleeve</th><th className="is-num">Target</th><th className="is-num">Actual</th>
                <th className="is-num">Drift</th><th className="is-num">Names</th><th className="is-num">Value</th>
              </tr>
            </thead>
            <tbody>
              {(['defensive', 'core', 'thematic'] as const).map((k) => {
                const a = m.sleeveActual[k]
                const t = D.mandate.sleeveTarget[k]
                const names = m.holdings.filter((h: any) => h.sleeve === k)
                return (
                  <tr key={k} className="is-clickable" onClick={() => ctx.navigate('portfolio')}>
                    <td><span className="row" style={{ gap: 7 }}><i style={{ width: 8, height: 8, background: SLEEVE_COLOR[k], display: 'inline-block' }} />{SLEEVE_LABEL[k]}</span></td>
                    <td className="is-num">{pct(t, 1)}</td>
                    <td className="is-num">{pct(a, 2)}</td>
                    <td className={`is-num ${Math.abs(a - t) > D.mandate.driftBand ? 'neg' : 'mute'}`}>{signedPct(a - t, 2)}</td>
                    <td className="is-num">{names.length}</td>
                    <td className="is-num">{money(names.reduce((s: number, h: any) => s + h.value, 0))}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </Panel>

        <Panel title="Largest positions" meta="by market value" flush note={
          <button className="btn btn--sm" onClick={() => ctx.navigate('tickets')}>All {D.tickets.length} tickets</button>
        }>
          <table className="dt dt--compact">
            <thead>
              <tr><th>Ticker</th><th>Sleeve</th><th className="is-num">Weight</th><th className="is-num">Day</th></tr>
            </thead>
            <tbody>
              {[...m.holdings].sort((a: any, b: any) => b.value - a.value).slice(0, 6).map((h: any) => (
                <tr key={h.ticker}>
                  <td className="is-key">{h.ticker}</td>
                  <td className="mute">{SLEEVE_LABEL[h.sleeve]} · {h.kind.toUpperCase()}</td>
                  <td className="is-num">{pct(h.weight, 2)}</td>
                  <td className={`is-num ${h.pnl >= 0 ? 'pos' : 'neg'}`}>{signedPct(h.pnl, 2)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      </div>

      <div className="row row--wrap" style={{ marginTop: 16, gap: 8 }}>
        <Chip tone="plain">Model output — not a guaranteed result or personal financial advice</Chip>
      </div>
    </div>
  )
}

function Metricish({ k, v }: { k: string; v: number }) {
  return (
    <div className="metric">
      <div className="metric__label lbl">{k}</div>
      <div className="metric__value">{v}</div>
    </div>
  )
}
