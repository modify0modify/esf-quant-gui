import { useState } from 'react'
import type { Ctx } from '../App'
import { D } from '../data'
import { Panel, Chip, Drawer, Seg, Kpi, Th, useSort, Search, Empty } from '../components/ui'
import { SLEEVE_COLOR, SLEEVE_LABEL } from '../components/charts'
import { money, money as m2, num, pct } from '../lib/format'

export default function Tickets({ ctx }: { ctx: Ctx }) {
  const [filter, setFilter] = useState<'all' | 'checks' | 'etf' | 'stock'>('all')
  const [q, setQ] = useState('')
  const [open, setOpen] = useState<any | null>(null)
  const [filled, setFilled] = useState<Record<string, boolean>>({})

  let rows = D.tickets as any[]
  if (filter === 'checks') rows = rows.filter((t) => t.checks)
  if (filter === 'etf') rows = rows.filter((t) => t.kind === 'etf')
  if (filter === 'stock') rows = rows.filter((t) => t.kind === 'stock')
  if (q.trim()) rows = rows.filter((t) => t.ticker.includes(q.trim().toUpperCase()))

  const { sorted, sort, toggle } = useSort(rows, { key: 'estCost', dir: 'desc' })

  const deployed = D.tickets.reduce((s: number, t: any) => s + t.estCost, 0)
  const cash = D.mandate.capital - deployed
  const withChecks = D.tickets.filter((t: any) => t.checks).length
  const filledCount = Object.values(filled).filter(Boolean).length

  const copyOrders = async () => {
    const text = (D.tickets as any[])
      .map((t) => `${t.side} ${t.ticker} ${t.shares} @ limit ${t.limitPrice.toFixed(2)}`)
      .join('\n')
    try {
      await navigator.clipboard.writeText(text)
      ctx.toast('Copied', `${D.tickets.length} order lines copied to the clipboard.`)
    } catch {
      ctx.toast('Clipboard blocked', 'The browser blocked clipboard access — the order list is still shown in the table.', 'warn')
    }
  }

  return (
    <div className="view">
      <div className="view__lede">
        <div>
          <h2 className="view__heading">Trade tickets</h2>
          <p className="view__desc">
            One ticket per target position, rounded to whole shares at a limit price {pct(0.005, 1)} above the reference. Cash is not
            deployed in full; the residual stays in the account.
          </p>
        </div>
        <div className="row">
          <button className="btn" onClick={copyOrders}>Copy order list</button>
          <button
            className="btn btn--primary"
            onClick={() => {
              const next: Record<string, boolean> = {}
              ;(D.tickets as any[]).forEach((t) => { next[t.ticker] = true })
              setFilled(next)
              ctx.toast('Marked locally', 'All tickets marked filled for this session only — no orders were sent anywhere.')
            }}
          >
            Mark all filled
          </button>
        </div>
      </div>

      <div className="grid grid--split">
        <Panel
          title="Order list"
          meta={`${D.tickets.length} tickets · ${money(deployed)} of ${money(D.mandate.capital)}`}
          flush
          note={
            <span>
              Ticket rows with a check must be confirmed before trading — for example verifying that the ticker exists on the simulator.
              {filledCount > 0 && ` ${filledCount} marked filled locally.`}
            </span>
          }
        >
          <div className="toolbar">
            <Search value={q} onChange={setQ} placeholder="Filter ticker" />
            <Seg
              value={filter} onChange={setFilter} label="Show"
              options={[
                { value: 'all', label: 'All' },
                { value: 'checks', label: `Checks ${withChecks}` },
                { value: 'etf', label: 'ETFs' },
                { value: 'stock', label: 'Stocks' },
              ]}
            />
            <span className="toolbar__spacer tick mute">{sorted.length} rows</span>
          </div>

          {sorted.length === 0 ? (
            <Empty title="No tickets" body="No ticket matches this filter." action={
              <button className="btn btn--sm" onClick={() => { setQ(''); setFilter('all') }}>Reset</button>
            } />
          ) : (
            <div className="tablewrap">
              <table className="dt dt--compact">
                <thead>
                  <tr>
                    <Th k="ticker" sort={sort} onSort={toggle}>Ticker</Th>
                    <th>Side</th>
                    <Th k="shares" sort={sort} onSort={toggle} num>Shares</Th>
                    <Th k="refPrice" sort={sort} onSort={toggle} num>Ref</Th>
                    <Th k="limitPrice" sort={sort} onSort={toggle} num>Limit</Th>
                    <Th k="estCost" sort={sort} onSort={toggle} num>Est. cost</Th>
                    <Th k="targetW" sort={sort} onSort={toggle} num>Target w</Th>
                    <Th k="actualW" sort={sort} onSort={toggle} num>Actual w</Th>
                    <th>Check</th>
                    <th>Filled</th>
                  </tr>
                </thead>
                <tbody>
                  {sorted.map((t: any) => (
                    <tr key={t.ticker} className="is-clickable" onClick={() => setOpen(t)}>
                      <td className="is-key">
                        {t.ticker}
                        <span className="sub"><i style={{ display: 'inline-block', width: 6, height: 6, background: SLEEVE_COLOR[t.sleeve], marginRight: 5 }} />{SLEEVE_LABEL[t.sleeve]} · {t.kind.toUpperCase()}</span>
                      </td>
                      <td><Chip tone={t.side === 'BUY' ? 'pass' : 'fail'}>{t.side}</Chip></td>
                      <td className="is-num">{t.shares}</td>
                      <td className="is-num mute">{m2(t.refPrice, 2)}</td>
                      <td className="is-num">{m2(t.limitPrice, 2)}</td>
                      <td className="is-num">{money(t.estCost)}</td>
                      <td className="is-num">{pct(t.targetW, 2)}</td>
                      <td className="is-num">{pct(t.actualW, 2)}</td>
                      <td>{t.checks ? <Chip tone="warn">Verify</Chip> : <span className="mute">—</span>}</td>
                      <td onClick={(e) => e.stopPropagation()}>
                        <label className="check">
                          <input
                            type="checkbox"
                            checked={!!filled[t.ticker]}
                            onChange={(e) => {
                              setFilled((f) => ({ ...f, [t.ticker]: e.target.checked }))
                              if (e.target.checked) ctx.toast('Marked locally', `${t.ticker} marked filled in this session — not an execution record.`)
                            }}
                            aria-label={`Mark ${t.ticker} filled`}
                          />
                        </label>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Panel>

        <div className="stack">
          <Panel title="Deployment" flush>
            <div className="metrics">
              <Kpi k="Deployed" v={money(deployed)} x={pct(deployed / D.mandate.capital, 1) + ' of capital'} />
              <Kpi k="Cash left" v={money(cash)} x={pct(cash / D.mandate.capital, 1)} />
            </div>
            <div className="metrics">
              <Kpi k="Tickets" v={D.tickets.length} x="12 – 18 in mandate" />
              <Kpi k="Checks open" v={withChecks} x="before trading" />
            </div>
          </Panel>

          <Panel title="Trade log" meta="trade_log.csv" flush
            note={<span>Planned orders written by the last pipeline run (trade_log.csv, status PLANNED). Filled marks here are session state only — nothing is routed to a broker.</span>}>
            <table className="dt dt--compact">
              <thead><tr><th>Date</th><th>Ticker</th><th>Side</th><th className="is-num">Shares</th><th>Status</th></tr></thead>
              <tbody>
                {(D.tickets as any[]).slice(0, 7).map((t) => (
                  <tr key={t.ticker}>
                    <td className="mute">{D.mandate.start}</td>
                    <td className="is-key">{t.ticker}</td>
                    <td>{t.side}</td>
                    <td className="is-num">{t.shares}</td>
                    <td><Chip tone={filled[t.ticker] ? 'pass' : 'plain'}>{filled[t.ticker] ? 'FILLED' : 'PLANNED'}</Chip></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        </div>
      </div>

      <Drawer open={!!open} onClose={() => setOpen(null)} labelledBy="t-title">
        {open && (
          <>
            <div className="drawer__head">
              <div>
                <div className="drawer__title" id="t-title">{open.ticker}</div>
                <div className="drawer__sub">{open.mission}</div>
              </div>
              <button className="btn btn--sm" onClick={() => setOpen(null)}>Close</button>
            </div>
            <div className="drawer__body">
              <div className="row row--wrap" style={{ gap: 6, marginBottom: 12 }}>
                <Chip tone={open.side === 'BUY' ? 'pass' : 'fail'}>{open.side} {open.shares}</Chip>
                <Chip tone="plain">Rank {open.rank}</Chip>
                <Chip tone="plain">Score {num(open.score, 2)}</Chip>
                <Chip tone="plain">Stability {pct(open.stability, 0)}</Chip>
                {open.checks && <Chip tone="warn">{open.checks}</Chip>}
              </div>
              <dl className="kv">
                <dt>Reference price</dt><dd>{money(open.refPrice, 2)}</dd>
                <dt>Limit price</dt><dd>{money(open.limitPrice, 2)}</dd>
                <dt>Estimated cost</dt><dd>{money(open.estCost)}</dd>
                <dt>Target / actual weight</dt><dd>{pct(open.targetW, 2)} / {pct(open.actualW, 2)}</dd>
                <dt>Beta</dt><dd>{num(open.beta, 3)}</dd>
                <dt>Annualised volatility</dt><dd>{pct(open.annVol, 1)}</dd>
                <dt>Next earnings</dt><dd>{open.nextEarnings || '—'}</dd>
              </dl>
              <div style={{ marginTop: 16 }}>
                <div className="lbl" style={{ marginBottom: 6 }}>Rationale</div>
                <p style={{ fontSize: 12.5, lineHeight: 1.6, color: 'var(--ink-2)' }}>{open.rationale}</p>
              </div>
              <div className="row" style={{ marginTop: 18, gap: 8 }}>
                <button
                  className="btn btn--primary"
                  onClick={() => {
                    setFilled((f) => ({ ...f, [open.ticker]: !f[open.ticker] }))
                    ctx.toast('Marked locally', `${open.ticker} ${filled[open.ticker] ? 'reopened' : 'marked filled'} — session state only, not an execution record.`)
                  }}
                >
                  {filled[open.ticker] ? 'Reopen ticket' : 'Mark filled'}
                </button>
                <button className="btn" onClick={() => ctx.navigate('monitor')}>Add to holdings</button>
              </div>
            </div>
          </>
        )}
      </Drawer>
    </div>
  )
}
