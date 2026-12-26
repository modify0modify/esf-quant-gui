import { useMemo, useState } from 'react'
import type { Ctx } from '../App'
import { D } from '../data'
import { Panel, Search, Seg, Tabs, Th, useSort, Chip, Drawer, Empty, Bars } from '../components/ui'
import { SLEEVE_COLOR, SLEEVE_LABEL } from '../components/charts'
import { money, num, pct, vol, sign, titleCase } from '../lib/format'

type Tab = 'gates' | 'shortlist' | 'universe'

export default function Universe({ ctx }: { ctx: Ctx }) {
  const [tab, setTab] = useState<Tab>('gates')
  const [q, setQ] = useState('')
  const [status, setStatus] = useState<'all' | 'PASS' | 'FAIL' | 'short'>('all')
  const [sleeve, setSleeve] = useState<string>('all')
  const [open, setOpen] = useState<any | null>(null)

  const gates = useMemo(() => {
    let rows = D.gateReport as any[]
    if (status === 'PASS') rows = rows.filter((r) => r.status === 'PASS')
    if (status === 'FAIL') rows = rows.filter((r) => r.status === 'FAIL')
    if (status === 'short') rows = rows.filter((r) => r.shortlisted)
    if (sleeve !== 'all') rows = rows.filter((r) => r.sleeve === sleeve)
    const qq = q.trim().toUpperCase()
    if (qq) rows = rows.filter((r) => r.ticker.includes(qq) || (r.name || '').toUpperCase().includes(qq))
    return rows
  }, [q, status, sleeve])

  const { sorted, sort, toggle } = useSort(gates, { key: 'adv', dir: 'desc' })
  const counts = useMemo(() => ({
    pass: (D.gateReport as any[]).filter((r) => r.status === 'PASS').length,
    fail: (D.gateReport as any[]).filter((r) => r.status === 'FAIL').length,
    short: (D.gateReport as any[]).filter((r) => r.shortlisted).length,
  }), [])

  const reasonCounts = useMemo(() => {
    const m: Record<string, number> = {}
    ;(D.gateReport as any[]).forEach((r) => {
      ;(r.reasons || '').split(';').map((s: string) => s.trim()).filter(Boolean).forEach((s: string) => {
        m[s] = (m[s] || 0) + 1
      })
    })
    return Object.entries(m).sort((a, b) => b[1] - a[1])
  }, [])

  const maxAdv = 2.2e9

  return (
    <div className="view">
      <div className="view__lede">
        <div>
          <h2 className="view__heading">Universe &amp; screen</h2>
          <p className="view__desc">
            Every candidate passes through hard gates — liquidity, volatility, quality and mission exclusions. Names that survive are
            scored inside their sleeve, de-duplicated by correlation, and the top K per bucket reach the optimiser.
          </p>
        </div>
        <div className="metrics" style={{ border: '1px solid var(--rule)', background: 'var(--surface)' }}>
          <div className="metric"><div className="metric__label lbl">Universe</div><div className="metric__value">{D.gateReport.length}</div></div>
          <div className="metric"><div className="metric__label lbl">Pass</div><div className="metric__value pos">{counts.pass}</div></div>
          <div className="metric"><div className="metric__label lbl">Fail</div><div className="metric__value neg">{counts.fail}</div></div>
          <div className="metric"><div className="metric__label lbl">Shortlist</div><div className="metric__value">{counts.short}</div></div>
        </div>
      </div>

      <div style={{ marginBottom: 14 }}>
        <Tabs
          value={tab} onChange={setTab}
          tabs={[
            { value: 'gates', label: 'Gate report', count: D.gateReport.length },
            { value: 'shortlist', label: 'Shortlist', count: D.shortlist.length },
            { value: 'universe', label: 'Universe lists', count: D.gateReport.length },
          ]}
        />
      </div>

      {tab === 'gates' && (
        <>
          <Panel flush className="panel">
            <div className="toolbar">
              <Search value={q} onChange={setQ} placeholder="Search ticker or name" />
              <Seg
                value={status} onChange={setStatus} label="Status"
                options={[
                  { value: 'all', label: 'All' },
                  { value: 'PASS', label: `Pass ${counts.pass}` },
                  { value: 'FAIL', label: `Fail ${counts.fail}` },
                  { value: 'short', label: `Shortlisted ${counts.short}` },
                ]}
              />
              <div className="row" role="group" aria-label="Sleeve filter">
                <span className="filter-lbl">Sleeve</span>
                <div className="pill-group">
                  {['all', 'defensive', 'core', 'thematic'].map((s) => (
                    <button key={s} className="pill" aria-pressed={sleeve === s} onClick={() => setSleeve(s)}>
                      {s !== 'all' && <i style={{ background: SLEEVE_COLOR[s] }} />}
                      {s === 'all' ? 'All' : SLEEVE_LABEL[s]}
                    </button>
                  ))}
                </div>
              </div>
              <span className="toolbar__spacer tick mute">{sorted.length} of {D.gateReport.length} rows</span>
            </div>

            {sorted.length === 0 ? (
              <Empty
                title="No candidates match"
                body="Nothing in the gate report fits this filter. Clear the search or widen the status."
                action={<button className="btn btn--sm" onClick={() => { setQ(''); setStatus('all'); setSleeve('all') }}>Reset filters</button>}
              />
            ) : (
              <div className="tablewrap" style={{ maxHeight: 'calc(100vh - 298px)' }}>
                <table className="dt dt--compact">
                  <thead>
                    <tr>
                      <Th k="ticker" sort={sort} onSort={toggle}>Ticker</Th>
                      <Th k="sleeve" sort={sort} onSort={toggle}>Sleeve / kind</Th>
                      <Th k="status" sort={sort} onSort={toggle}>Gate</Th>
                      <Th k="adv" sort={sort} onSort={toggle} num>ADV 60d</Th>
                      <Th k="annVol" sort={sort} onSort={toggle} num>Ann. vol</Th>
                      <Th k="beta" sort={sort} onSort={toggle} num>Beta</Th>
                      <Th k="mom121" sort={sort} onSort={toggle} num>Mom 12–1</Th>
                      <Th k="maxDd1y" sort={sort} onSort={toggle} num>Max DD 1y</Th>
                      <Th k="lastPrice" sort={sort} onSort={toggle} num>Last</Th>
                      <Th>Failed on</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {sorted.map((r: any) => (
                      <tr key={r.ticker} className="is-clickable" onClick={() => setOpen(r)} id={`row-${r.ticker}`}>
                        <td className="is-key">
                          {r.ticker}
                          <span className="sub trunc" style={{ maxWidth: 220 }}>{r.name || r.mission}</span>
                        </td>
                        <td>
                          <span className="row" style={{ gap: 6 }}>
                            <i style={{ width: 7, height: 7, background: SLEEVE_COLOR[r.sleeve], display: 'inline-block' }} />
                            {SLEEVE_LABEL[r.sleeve]} <span className="mute tick" style={{ fontSize: 10 }}>{r.kind.toUpperCase()}</span>
                            {r.shortlisted && <Chip tone="pass">Short</Chip>}
                          </span>
                        </td>
                        <td>
                          <Chip tone={r.status === 'PASS' ? 'pass' : 'fail'}>{r.status}</Chip>
                        </td>
                        <td className="is-num">{vol(r.adv)}</td>
                        <td className="is-num">{pct(r.annVol, 1)}</td>
                        <td className="is-num">{num(r.beta, 2)}</td>
                        <td className={`is-num ${sign(r.mom121)}`}>{r.mom121 === null ? '—' : pct(r.mom121, 1)}</td>
                        <td className={`is-num ${sign(r.maxDd1y)}`}>{r.maxDd1y === null ? '—' : pct(r.maxDd1y, 1)}</td>
                        <td className="is-num">{money(r.lastPrice, 2)}</td>
                        <td className="mute" style={{ fontSize: 11.5 }}>
                          <span className="trunc" style={{ maxWidth: 210, display: 'block' }}>{r.status === 'FAIL' ? r.reasons.replace(/;\s*$/, '') : '—'}</span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Panel>

          <div className="grid grid--split" style={{ marginTop: 16 }}>
            <Panel title="Why names fail" meta="count by gate reason" flush>
              <div style={{ padding: '12px 14px', display: 'grid', gap: 8 }}>
                {reasonCounts.map(([reason, n]) => (
                  <div key={reason} style={{ display: 'grid', gridTemplateColumns: '150px 1fr 34px', gap: 10, alignItems: 'center' }}>
                    <span style={{ fontSize: 12 }}>{titleCase(reason)}</span>
                    <div style={{ height: 6, background: 'var(--paper-3)', position: 'relative' }}>
                      <i style={{ position: 'absolute', inset: 0, right: 'auto', width: `${(n / reasonCounts[0][1]) * 100}%`, background: 'var(--oxide)' }} />
                    </div>
                    <span className="num" style={{ textAlign: 'right', fontSize: 11 }}>{n}</span>
                  </div>
                ))}
                <p className="mute" style={{ fontSize: 11, marginTop: 2 }}>
                  A name can fail more than one gate. Loosen one gate at a time and in small steps when the shortlist is thin.
                </p>
              </div>
            </Panel>
            <Panel title="Loosening guide" meta="from the operations guide" flush>
              <ul style={{ padding: '12px 14px', display: 'grid', gap: 7, fontSize: 12 }}>
                <li className="row row--between"><span>VOL_CAP</span><span className="num">+0.02</span></li>
                <li className="row row--between"><span>MIN_ROE_CORE</span><span className="num">−0.01 to −0.02</span></li>
                <li className="row row--between"><span>MAX_DE</span><span className="num">+0.25</span></li>
                <li className="row row--between"><span>MIN_ADV</span><span className="num">−10 to −20%</span></li>
                <li className="row row--between" style={{ borderTop: '1px solid var(--rule)', paddingTop: 8 }}><span className="mute">Never remove</span><span className="mono" style={{ fontSize: 10.5 }}>EXCLUDE_KEYWORDS · BLACKLIST</span></li>
              </ul>
            </Panel>
          </div>
        </>
      )}

      {tab === 'shortlist' && (
        <div className="grid grid--split">
          <Panel title="Shortlist" meta="scored within sleeve" flush>
            <div className="tablewrap" style={{ maxHeight: 'calc(100vh - 262px)' }}>
              <table className="dt dt--compact">
                <thead>
                  <tr>
                    <th>Ticker</th><th>Sleeve</th><th className="is-num">Rank</th><th>Score</th>
                    <th className="is-num">Stability</th><th className="is-num">Vol</th><th className="is-num">Beta</th>
                  </tr>
                </thead>
                <tbody>
                  {[...D.shortlist].sort((a: any, b: any) => a.sleeve.localeCompare(b.sleeve) || a.rank - b.rank).map((s: any) => (
                    <tr key={s.ticker} className="is-clickable"
                      onClick={() => setOpen((D.gateReport as any[]).find((g) => g.ticker === s.ticker))}>
                      <td className="is-key">{s.ticker}<span className="sub trunc" style={{ maxWidth: 190 }}>{s.name}</span></td>
                      <td><span className="row" style={{ gap: 6 }}><i style={{ width: 7, height: 7, background: SLEEVE_COLOR[s.sleeve], display: 'inline-block' }} />{SLEEVE_LABEL[s.sleeve]} <span className="mute tick" style={{ fontSize: 10 }}>{s.kind.toUpperCase()}</span></span></td>
                      <td className="is-num">{s.rank}/{s.groupSize}</td>
                      <td style={{ width: 120 }}><Bars v={Math.max(0, s.score)} max={6} tone="var(--pine)" /></td>
                      <td className={`is-num ${s.stability < 0.7 ? 'neg' : ''}`}>{pct(s.stability, 0)}</td>
                      <td className="is-num">{pct(s.annVol, 1)}</td>
                      <td className="is-num">{num(s.beta, 2)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
          <Panel title="Selected detail" meta={open ? open.ticker : 'pick a row'} flush>
            {open ? <Detail r={open} compact /> : <Empty title="No name selected" body="Choose a shortlisted ticker to read its gate summary." />}
          </Panel>
        </div>
      )}

      {tab === 'universe' && <UniverseLists />}

      <Drawer open={!!open} onClose={() => setOpen(null)} labelledBy="d-title">
        {open && (
          <>
            <div className="drawer__head">
              <div>
                <div className="drawer__title" id="d-title">{open.ticker}</div>
                <div className="drawer__sub">{open.name || open.mission} · {SLEEVE_LABEL[open.sleeve]} {open.kind}</div>
              </div>
              <button className="btn btn--sm" onClick={() => setOpen(null)}>Close</button>
            </div>
            <div className="drawer__body">
              <div className="row" style={{ gap: 8, marginBottom: 14 }}>
                <Chip tone={open.status === 'PASS' ? 'pass' : 'fail'} dot>{open.status}</Chip>
                {open.shortlisted && <Chip tone="pass">Shortlisted</Chip>}
                {open.status === 'FAIL' && <Chip tone="fail">Failed: {open.reasons.replace(/;\s*$/, '')}</Chip>}
              </div>
              <Detail r={open} />
              <div className="row" style={{ marginTop: 16 }}>
                <button className="btn" onClick={() => { ctx.navigate('config'); ctx.toast('Context', `Gate thresholds for ${open.ticker} live in Configuration › Gates.`) }}>
                  Open gate configuration
                </button>
              </div>
            </div>
          </>
        )}
      </Drawer>
    </div>
  )
}

function Detail({ r, compact }: { r: any; compact?: boolean }) {
  const sl = (D.shortlist as any[]).find((s) => s.ticker === r.ticker)
  const rows: [string, any][] = [
    ['Rank in group', sl ? `${sl.rank}/${sl.groupSize}` : '—'],
    ['Median ADV (60d)', vol(r.adv)],
    ['Annualised vol', pct(r.annVol, 1)],
    ['Excess kurtosis', num(r.kurt, 1)],
    ['Beta vs SPY', num(r.beta, 2)],
    ['Momentum 12–1', pct(r.mom121, 1)],
    ['Gap to 200d SMA', pct(r.sma200Gap, 1)],
    ['Max drawdown 1y', pct(r.maxDd1y, 1)],
    ['Last price', money(r.lastPrice, 2)],
    ['ROE', r.roe === null ? '—' : pct(r.roe, 1)],
    ['Debt / equity', num(r.de, 2)],
    ['Dividend yield', pct(r.divYield, 2)],
    ['Expense ratio', r.expense === null ? '—' : pct(r.expense, 2)],
    ['Payout ratio', r.payout === null ? '—' : pct(r.payout, 1)],
    ['Data coverage', pct(r.coverage, 1)],
    ['Fundamentals source', r.fundamentalSource || '—'],
    ['Fundamentals as of', r.fundamentalAsOf || '—'],
    ['Gate summary', sl?.gateSummary || '—'],
  ]
  return (
    <div style={{ padding: compact ? '12px 14px' : 0 }}>
      {r.notes && <p className="mute" style={{ fontSize: 11.5, marginBottom: 8 }}>{r.notes}</p>}
      <div className="row row--wrap" style={{ gap: 6, marginBottom: compact ? 10 : 0 }}>
        <Chip tone="plain">{SLEEVE_LABEL[r.sleeve]}</Chip>
        <Chip tone="plain">{r.kind.toUpperCase()}</Chip>
        {r.sector && r.sector !== '' && <Chip tone="plain">{r.sector}</Chip>}
      </div>
      <dl className="kv">
        {rows.filter(([, v]) => v !== undefined).map(([k, v]) => (
          <div key={k} style={{ display: 'contents' }}>
            <dt>{k}</dt><dd>{v}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}

function UniverseLists() {
  const u = D.universe
  const groups: [string, string[]][] = [
    ['Defensive ETFs', u.defensiveEtf],
    ['Core ETFs', u.coreEtf],
    ['Thematic ETFs', u.thematicEtf],
    ['Thematic stocks', u.thematicStock],
    ['Core stocks', u.coreStock ?? []],
    ['Excluded industry keywords', u.excludeKeywords],
    ['Blacklisted tickers', u.blacklist],
  ]
  return (
    <div className="grid grid--3">
      {groups.map(([title, items]) => (
        <Panel key={title} title={title} meta={`${items.length}`} flush>
          <div style={{ padding: '12px 14px' }} className="row row--wrap">
            {items.map((t) => (
              <span key={t} className="pill" style={{ textTransform: title.startsWith('Excluded') ? 'none' : undefined }}>{t}</span>
            ))}
          </div>
        </Panel>
      ))}
    </div>
  )
}
