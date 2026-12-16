import { useMemo, useState } from 'react'
import type { Ctx } from '../App'
import { D } from '../data'
import { Panel, Chip, Seg, Kpi, Th, useSort, Search, Empty, Field } from '../components/ui'
import { DriftChart, SLEEVE_COLOR, SLEEVE_LABEL, SleeveStrip } from '../components/charts'
import { money, num, pct, signedPct, signedMoney } from '../lib/format'

export default function Monitor({ ctx }: { ctx: Ctx }) {
  const m = D.monitor
  const [status, setStatus] = useState<'all' | 'OK' | 'WATCH' | 'TRIM'>('all')
  const [q, setQ] = useState('')
  const [refreshing, setRefreshing] = useState(false)
  const [draft, setDraft] = useState<Record<string, number>>(
    Object.fromEntries((D.monitor.holdings as any[]).map((h) => [h.ticker, h.shares])),
  )

  const rows = useMemo(() => {
    let r = m.holdings as any[]
    if (status !== 'all') r = r.filter((h) => h.status === status)
    if (q.trim()) r = r.filter((h) => h.ticker.includes(q.trim().toUpperCase()))
    return r
  }, [status, q])
  const { sorted, sort, toggle } = useSort(rows, { key: 'value', dir: 'desc' })

  const drift = (['defensive', 'core', 'thematic'] as const).map((k) => ({
    key: k,
    label: SLEEVE_LABEL[k],
    drift: (m.sleeveActual[k] ?? 0) - D.mandate.sleeveTarget[k],
  }))

  const total = m.value + m.cash
  const dirty = (D.monitor.holdings as any[]).some((h) => draft[h.ticker] !== h.shares)

  const refresh = () => {
    setRefreshing(true)
    window.setTimeout(() => {
      setRefreshing(false)
      ctx.toast('Monitor refreshed', 'Simulated refresh — prices and GARCH forecasts would come from data.py on the real system.')
    }, 900)
  }

  return (
    <div className="view">
      <div className="view__lede">
        <div>
          <h2 className="view__heading">Daily monitor</h2>
          <p className="view__desc">
            Run after each trading day. It reads the holdings file, re-prices the book, checks sleeve drift and the beta band, then
            flags any holding whose one-day volatility forecast exceeds {num(D.config.monitor[0].value, 1)}× its realised level.
          </p>
        </div>
        <div className="row">
          <Chip tone="plain">{m.model} · EWMA fallback 0.94</Chip>
          <button className="btn" onClick={refresh} disabled={refreshing}>{refreshing ? 'Refreshing…' : 'Refresh monitor'}</button>
        </div>
      </div>

      <div className="grid grid--split">
        <Panel title="Book" meta={`as of ${m.asOf}`} flush
          note={<span>P&amp;L is measured against the {money(D.mandate.capital)} starting capital, not against the previous close.</span>}>
          <div className="metrics">
            <div className="metric">
              <div className="metric__label lbl">Total value</div>
              <div className="metric__value">{money(total)}</div>
              <div className={`metric__sub ${m.pnl >= 0 ? 'pos' : 'neg'}`}>{signedMoney(total - D.mandate.capital)} · {signedPct(m.pnl, 2)}</div>
            </div>
            <Kpi k="Holdings" v={money(m.value)} x={`${m.holdings.length} positions`} />
            <Kpi k="Cash" v={money(m.cash)} x={pct(m.cash / total, 1)} />
            <Kpi k="Beta" v={num(m.beta, 2)} x={`band ${D.mandate.betaLo}–${D.mandate.betaHi}`} tone="neg" />
            <Kpi k="Forecast vol" v={pct(m.forecastVol, 1)} x={`realised ${pct(m.realisedVol, 1)}`} />
          </div>
        </Panel>

        <Panel title="Sleeve drift" meta={`band ±${pct(D.mandate.driftBand, 0)}`} flush
          note={<span>Shaded region is the ±3% IPS tolerance. Anything outside it triggers a rebalance review, not an automatic trade.</span>}>
          <div style={{ padding: '8px 6px 0 0' }}>
            <DriftChart rows={drift} band={D.mandate.driftBand} />
          </div>
          <div style={{ padding: '0 14px 12px' }}>
            <SleeveStrip values={m.sleeveActual} targets={D.mandate.sleeveTarget} />
          </div>
        </Panel>
      </div>

      <div className="grid grid--split" style={{ marginTop: 16 }}>
        <Panel
          title="Per holding"
          meta={`${sorted.length} of ${m.holdings.length}`}
          flush
          actions={
            <Seg
              value={status} onChange={setStatus} label="Status"
              options={[
                { value: 'all', label: 'All' },
                { value: 'OK', label: 'OK' },
                { value: 'WATCH', label: 'Watch' },
                { value: 'TRIM', label: 'Trim' },
              ]}
            />
          }
        >
          <div className="toolbar">
            <Search value={q} onChange={setQ} placeholder="Filter holdings" />
            <span className="toolbar__spacer tick mute">
              {m.holdings.filter((h: any) => h.status !== 'OK').length} flagged
            </span>
          </div>
          {sorted.length === 0 ? (
            <Empty title="Nothing flagged" body="No holding matches this filter." action={
              <button className="btn btn--sm" onClick={() => { setQ(''); setStatus('all') }}>Show all</button>
            } />
          ) : (
            <table className="dt dt--compact">
              <thead>
                <tr>
                  <Th k="ticker" sort={sort} onSort={toggle}>Ticker</Th>
                  <Th k="weight" sort={sort} onSort={toggle} num>Weight</Th>
                  <Th k="beta" sort={sort} onSort={toggle} num>β</Th>
                  <Th k="forecastVol" sort={sort} onSort={toggle} num>Fc vol</Th>
                  <Th k="realisedVol" sort={sort} onSort={toggle} num>Realised</Th>
                  <Th k="spikeRatio" sort={sort} onSort={toggle} num>Spike</Th>
                  <th>200d</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((h: any) => (
                  <tr key={h.ticker}>
                    <td className="is-key">
                      {h.ticker}
                      <span className="sub"><i style={{ display: 'inline-block', width: 6, height: 6, background: SLEEVE_COLOR[h.sleeve], marginRight: 5 }} />{SLEEVE_LABEL[h.sleeve]}</span>
                    </td>
                    <td className="is-num">{pct(h.weight, 2)}</td>
                    <td className="is-num">{num(h.beta, 2)}</td>
                    <td className="is-num">{pct(h.forecastVol, 1)}</td>
                    <td className="is-num mute">{pct(h.realisedVol, 1)}</td>
                    <td className={`is-num ${h.spikeRatio > D.config.monitor[0].value ? 'neg' : ''}`}>{num(h.spikeRatio, 2)}×</td>
                    <td>{h.below200d ? <Chip tone="warn">Below</Chip> : <Chip tone="plain">Above</Chip>}</td>
                    <td>
                      <Chip tone={h.status === 'TRIM' ? 'fail' : h.status === 'WATCH' ? 'warn' : 'pass'}>{h.status}</Chip>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </Panel>

        <div className="stack">
          <Panel title="Alerts" meta={`${m.alerts.length}`} flush
            note={<span>Alarms fire on drift beyond the band, beta outside 0.50–0.65, and a volatility spike combined with a price below the 200-day average.</span>}>
            <div className="alert-list">
              {m.alerts.map((a: any, i: number) => (
                <div key={i} className={`alert alert--${a.level}`}>
                  <i className="alert__mark" />
                  <span>{a.text}</span>
                </div>
              ))}
            </div>
          </Panel>

          <Panel title="Holdings file" meta="data/holdings.csv" flush
            note={<span>Shares are the only editable field. Save writes to the local draft only — this prototype never touches the file.</span>}>
            <div style={{ padding: '12px 14px', display: 'grid', gap: 8, gridTemplateColumns: 'repeat(2, minmax(0,1fr))' }}>
              {(D.monitor.holdings as any[]).map((h) => (
                <Field key={h.ticker} label={h.ticker} htmlFor={`sh-${h.ticker}`} unit="shares">
                  <input
                    id={`sh-${h.ticker}`}
                    className="input"
                    type="number"
                    min={0}
                    step={1}
                    value={draft[h.ticker]}
                    onChange={(e) => setDraft((d) => ({ ...d, [h.ticker]: Number(e.target.value) }))}
                  />
                </Field>
              ))}
            </div>
            {dirty && (
              <div className="panel__note" style={{ justifyContent: 'space-between', alignItems: 'center' }}>
                <span>Unsaved holdings changes.</span>
                <div className="row" style={{ gap: 6 }}>
                  <button className="btn btn--sm" onClick={() => setDraft(Object.fromEntries((D.monitor.holdings as any[]).map((h) => [h.ticker, h.shares])))}>Revert</button>
                  <button
                    className="btn btn--sm btn--primary"
                    onClick={() => ctx.toast('Saved', 'Holdings draft saved locally. On the real system this writes data/holdings.csv.')}
                  >
                    Save draft
                  </button>
                </div>
              </div>
            )}
          </Panel>
        </div>
      </div>
    </div>
  )
}
