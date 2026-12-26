import { useMemo, useState } from 'react'
import type { Ctx } from '../App'
import { D } from '../data'
import { Panel, Seg, Chip, Th, useSort } from '../components/ui'
import { FrontierChart, SleeveStrip, SLEEVE_COLOR, SLEEVE_LABEL, shortName } from '../components/charts'
import { money, num, pct } from '../lib/format'

export default function Portfolio({ ctx }: { ctx: Ctx }) {
  const MAX_W: Record<string, number> = D.mandate.maxW
  const [sortKey, setSortKey] = useState<'weight' | 'beta' | 'vol'>('weight')
  const objective = ctx.objective
  const rows = useMemo(() => {
    const t = [...D.tickets].map((t: any) => ({ ...t, weight: t.targetW }))
      .sort((a: any, b: any) => b.weight - a.weight)
    const comp = (x: any) => (sortKey === 'weight' ? x.targetW : sortKey === 'beta' ? x.beta : x.annVol)
    return t.sort((a: any, b: any) => comp(b) - comp(a))
  }, [sortKey])

  const sleeveTotals: Record<string, number> = {}
  rows.forEach((r: any) => { sleeveTotals[r.sleeve] = (sleeveTotals[r.sleeve] ?? 0) + r.targetW })
  const invested = Object.values(sleeveTotals).reduce((a, b) => a + b, 0)
  const cash = D.mandate.capital - D.tickets.reduce((s: number, t: any) => s + t.estCost, 0)

  const active = D.comparison.find((c: any) => c.name === objective) ?? D.comparison[0]
  const muMap: Record<string, { mu: number; beta: number }> = {}
  D.muBeta.forEach((m: any) => { muMap[m.ticker] = m })

  return (
    <div className="view">
      <div className="view__lede">
        <div>
          <h2 className="view__heading">Portfolio construction</h2>
          <p className="view__desc">
            The optimiser maximises expected geometric growth <span className="mono">g = μ − σ²/2</span> subject to sleeve bands, the beta
            range, per-position caps and a minimum name count. Candidate objectives are compared on the same risk model.
          </p>
        </div>
        <Seg
          value={objective} onChange={ctx.setObjective} label="Objective"
          options={[
            { value: 'CHOSEN (max growth g)', label: 'Max g' },
            { value: 'Min variance', label: 'Min var' },
            { value: 'Max Sharpe', label: 'Max Sharpe' },
          ]}
        />
      </div>

      <div className="grid grid--split">
        <Panel
          title="Efficient frontier"
          meta={`Σ = Ledoit-Wolf shrunk · ${D.shortlist.length} shortlisted names`}
          note={<span>{D.frontier.length} solved frontier points. The active objective is filled; the other candidates are outlined. Axis scales are clipped to the relevant region.</span>}
        >
          <FrontierChart
            frontier={D.frontier}
            portfolios={D.comparison}
            active={objective}
          />
        </Panel>

        <Panel title="Objective comparison" meta={`${D.mandate.horizonDays}-day horizon · Student-t ν ${D.riskParams.tDof}`} flush
          note={<span>PT certainty equivalent is a diagnostic for client suitability under prospect theory, not a target.</span>}>
          <table className="dt dt--compact">
            <thead>
              <tr>
                <th>Candidate</th>
                <Th k="mu" num>μ</Th>
                <Th k="vol" num>σ</Th>
                <Th k="g" num>g</Th>
                <Th k="sharpe" num>Sharpe</Th>
                <Th k="cvar95" num>CVaR95</Th>
                <Th k="pEndUnder" num>P(&lt;100k)</Th>
              </tr>
            </thead>
            <tbody>
              {D.comparison.map((c: any) => {
                const on = c.name === objective
                return (
                  <tr key={c.name} aria-selected={on} className="is-clickable" onClick={() => ctx.setObjective(c.name)}>
                    <td style={{ fontWeight: on ? 600 : 400 }}>
                      <span className="row" style={{ gap: 6 }}>
                        <i style={{ width: 5, height: 5, borderRadius: '50%', background: on ? 'var(--pine)' : 'var(--rule-3)', display: 'inline-block' }} />
                        {shortName(c.name)}
                      </span>
                    </td>
                    <td className="is-num">{pct(c.mu, 2)}</td>
                    <td className="is-num">{pct(c.vol, 2)}</td>
                    <td className={`is-num ${on ? 'pos' : ''}`}>{pct(c.g, 2)}</td>
                    <td className="is-num">{num(c.sharpe, 2)}</td>
                    <td className="is-num">{money(c.cvar95)}</td>
                    <td className="is-num">{pct(c.pEndUnder, 1)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </Panel>
      </div>

      <div className="grid grid--split" style={{ marginTop: 16 }}>
        <Panel
          title="Sleeve allocation"
          meta={`${rows.length} positions · ${money(invested * D.mandate.capital)} invested · ${money(cash)} cash`}
          note={<span>Targets 40 / 45 / 15 with an optimiser tolerance of ±{pct(D.mandate.optTol, 0)}. Caps apply per (sleeve, kind).</span>}
        >
          <SleeveStrip values={sleeveTotals} targets={D.mandate.sleeveTarget} />
          <div className="strip-axis"><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>

          <div className="grid grid--3" style={{ marginTop: 14, gap: 0 }}>
            {(['defensive', 'core', 'thematic'] as const).map((k) => {
              const t = D.mandate.sleeveTarget[k]
              const a = sleeveTotals[k] ?? 0
              const n = rows.filter((r: any) => r.sleeve === k).length
              return (
                <div key={k} style={{ padding: '2px 14px 4px', borderLeft: k === 'defensive' ? 0 : '1px solid var(--rule)' }}>
                  <div className="lbl" style={{ marginBottom: 4 }}>
                    <span style={{ display: 'inline-block', width: 7, height: 7, background: SLEEVE_COLOR[k], marginRight: 6 }} />
                    {SLEEVE_LABEL[k]}
                  </div>
                  <div className="num" style={{ fontSize: 20, fontWeight: 500 }}>{pct(a, 1)}</div>
                  <div className="tick mute" style={{ fontSize: 10.5, marginTop: 2 }}>
                    target {pct(t, 0)} · {signed(a - t)} · {n} names
                  </div>
                </div>
              )
            })}
          </div>
        </Panel>

        <Panel title="Constraint status" meta="post-trade" flush>
          <div className="alert-list">
            <CheckRow ok={rows.length >= D.mandate.minN && rows.length <= D.mandate.maxN} label="Holdings count" value={`${rows.length}`} rule={`${D.mandate.minN} – ${D.mandate.maxN}`} />
            <CheckRow ok={rows.every((r: any) => r.actualW <= (MAX_W[`${r.sleeve}/${r.kind}`] ?? 1) + 1e-4)} label="Largest position" value={`${pct(Math.max(...rows.map((r: any) => r.actualW)), 2)}`} rule={`≤ ${pct(Math.max(...rows.map((r: any) => MAX_W[`${r.sleeve}/${r.kind}`] ?? 1)), 0)} cap`} />
            <CheckRow ok={Math.min(...rows.map((r: any) => r.actualW)) >= D.mandate.minW - 1e-4} label="Smallest position" value={`${pct(Math.min(...rows.map((r: any) => r.actualW)), 2)}`} rule={`≥ ${pct(D.mandate.minW, 2)} floor`} />
            <CheckRow ok={active.beta >= D.mandate.betaLo && active.beta <= D.mandate.betaHi} label="Portfolio beta" value={num(active.beta, 3)} rule={`${D.mandate.betaLo.toFixed(2)} – ${D.mandate.betaHi.toFixed(2)}`} />
            <CheckRow ok={cash <= 0.03 * D.mandate.capital} label="Cash residual" value={money(cash)} rule="≤ 3% of capital" />
            <CheckRow ok={!rows.some((r: any) => (D.universe.blacklist as string[]).includes(r.ticker))} label="Blacklisted holdings" value={String(rows.filter((r: any) => (D.universe.blacklist as string[]).includes(r.ticker)).length)} rule="none permitted" />
            {D.tickets.filter((t: any) => t.checks).map((t: any) => (
              <div className="alert alert--warn" key={t.ticker}>
                <i className="alert__mark" />
                <span><b style={{ fontWeight: 500 }}>{t.ticker}</b> — {t.checks}</span>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <div style={{ marginTop: 16 }}>
        <Panel
          title="Positions"
          meta="target weights from the optimiser"
          flush
          actions={
            <Seg
              value={sortKey} onChange={(v) => setSortKey(v as any)} label="Order"
              options={[
                { value: 'weight', label: 'Weight' },
                { value: 'beta', label: 'Beta' },
                { value: 'vol', label: 'Vol' },
              ]}
            />
          }
          note={<span>Target weight is the optimiser output; actual weight is after rounding to whole shares at the limit price. μ is the annualised expected return from CAPM blended with shrunk history.</span>}
        >
          <table className="dt dt--compact">
            <thead>
              <tr>
                <th>Ticker</th><th>Invoice</th><th>Sleeve</th>
                <Th num>Target w</Th><Th num>Actual w</Th><Th num>Cap</Th>
                <Th num>β</Th><Th num>Vol</Th><Th num>μ</Th><Th num>Score</Th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r: any) => {
                const cap = MAX_W[`${r.sleeve}/${r.kind}`] ?? 0
                const mu = muMap[r.ticker]?.mu
                return (
                  <tr key={r.ticker}>
                    <td className="is-key">{r.ticker}</td>
                    <td className="trunc" style={{ maxWidth: 220, fontSize: 11.5, color: 'var(--ink-2)' }}>{r.mission}</td>
                    <td><span className="row" style={{ gap: 6 }}><i style={{ width: 7, height: 7, background: SLEEVE_COLOR[r.sleeve], display: 'inline-block' }} />{SLEEVE_LABEL[r.sleeve]} <span className="mute tick" style={{ fontSize: 10 }}>{r.kind.toUpperCase()}</span></span></td>
                    <td className="is-num" style={{ width: 130 }}>
                      <div className="row" style={{ gap: 8, justifyContent: 'flex-end' }}>
                        <div style={{ width: 52 }}><div className="cellbar"><i style={{ width: `${(r.targetW / 0.25) * 100}%` }} /></div></div>
                        {pct(r.targetW, 2)}
                      </div>
                    </td>
                    <td className="is-num">{pct(r.actualW, 2)}</td>
                    <td className="is-num mute">{pct(cap, 0)}</td>
                    <td className="is-num">{num(r.beta, 2)}</td>
                    <td className="is-num">{pct(r.annVol, 1)}</td>
                    <td className={`is-num ${mu !== undefined && mu >= 0.10 ? '' : 'mute'}`}>{mu === undefined ? '—' : pct(mu, 1)}</td>
                    <td className="is-num">{num(r.score, 2)}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </Panel>
      </div>
    </div>
  )
}

const signed = (v: number) => (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v * 100).toFixed(2) + '%'

function CheckRow({ ok, label, value, rule }: { ok: boolean; label: string; value: string; rule: string }) {
  return (
    <div className={`alert alert--${ok ? 'info' : 'bad'}`}>
      <i className="alert__mark" style={ok ? { background: 'var(--pine)' } : undefined} />
      <span className="row row--between" style={{ alignItems: 'baseline' }}>
        <span>
          <b style={{ fontWeight: 500 }}>{label}</b> <span className="mute tick" style={{ fontSize: 10 }}>{rule}</span>
        </span>
        <span className="num" style={{ fontSize: 12 }}>{value}</span>
      </span>
    </div>
  )
}
