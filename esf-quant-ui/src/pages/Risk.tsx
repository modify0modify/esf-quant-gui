import { useState } from 'react'
import type { Ctx } from '../App'
import { D } from '../data'
import { Panel, Seg, Chip, Kpi, Th, useSort, Bars } from '../components/ui'
import { HistChart, shortName } from '../components/charts'
import { money, num, pct } from '../lib/format'

export default function Risk({ ctx }: { ctx: Ctx }) {
  const [markers, setMarkers] = useState<'both' | 'var' | 'off'>('both')
  const active = D.comparison.find((c: any) => c.name === ctx.objective) ?? D.comparison[0]
  const hist = (D.mcHists && D.mcHists[active.name]) || D.mcHist
  const hr: Record<string, number> = {}
  D.historicalRisk.forEach((h: any) => { hr[h.key] = h.value })
  const hist13 = hr[`hist_${D.mandate.horizonDays}d_VaR95`]
  const { sorted, sort, toggle } = useSort(D.ruin as any[], { key: 'monteCarlo', dir: 'desc' })

  return (
    <div className="view">
      <div className="view__lede">
        <div>
          <h2 className="view__heading">Risk &amp; scenarios</h2>
          <p className="view__desc">
            {D.mandate.horizonDays}-day terminal wealth simulated with correlated Student-t shocks — one shared χ² mixing draw per path-day,
            so assets crash together. VaR and CVaR are read off both the simulation and the realised history.
          </p>
        </div>
        <Seg
          value={ctx.objective} onChange={ctx.setObjective} label="Portfolio"
          options={[
            { value: 'CHOSEN (max growth g)', label: 'Chosen' },
            { value: 'Min variance', label: 'Min var' },
            { value: 'SPY 100%', label: 'SPY' },
          ]}
        />
      </div>

      <div className="grid grid--split">
        <Panel
          title="Terminal wealth distribution"
          meta={`${num(D.riskParams.paths, 0)} paths · ν = ${D.riskParams.tDof} · seed ${D.riskParams.seed}`}
          actions={
            <Seg
              value={markers} onChange={setMarkers} label="Markers"
              options={[{ value: 'both', label: 'VaR+CVaR' }, { value: 'var', label: 'VaR' }, { value: 'off', label: 'None' }]}
            />
          }
          note={<span>Bars left of the VaR line are the 5% worst outcomes. Lognormal GBM is shown in the comparison table as a baseline; it understates the tail.</span>}
        >
          <div style={{ position: 'relative' }}>
            <HistChart hist={hist} />
            {markers === 'off' && (
              <div style={{ position: 'absolute', inset: 0, background: 'rgba(251,250,246,0.55)', pointerEvents: 'none' }} />
            )}
          </div>
          <div className="legend" style={{ paddingBottom: 4 }}>
            <span className="legend__item"><i className="legend__swatch" style={{ background: 'var(--data-2)' }} />Simulated paths</span>
            <span className="legend__item"><i className="legend__swatch" style={{ background: 'var(--oxide)' }} />Worst 5%</span>
            <span className="legend__item"><i className="legend__swatch legend__swatch--line" style={{ background: 'var(--ink)' }} />Mean {money(hist.mean)}</span>
          </div>
        </Panel>

        <div className="stack">
          <Panel title="Loss at the horizon" meta={shortName(active.name)} flush>
            <div className="metrics">
              <Kpi k="VaR 95% ($)" v={money(active.var95)} x="5th percentile" tone="neg" />
              <Kpi k="CVaR 95% ($)" v={money(active.cvar95)} x="mean of tail" tone="neg" />
            </div>
            <div className="metrics">
              <Kpi k="GBM CVaR ($)" v={money(active.gbmCvar95)} x="baseline, thinner tail" />
              <Kpi k="P(end < $100k)" v={pct(active.pEndUnder, 1)} x="probability of a loss" />
            </div>
            <div className="panel__note">
              <span>
                Realised {D.mandate.horizonDays}-day VaR over the trailing history is {pct(hist13, 2)} — ${money(hist13 * D.mandate.capital)} on current capital.
              </span>
            </div>
          </Panel>

          <Panel title="Historical risk" meta="realised returns" flush
            note={<span>Excess kurtosis {num(hr.excess_kurtosis, 1)} against a normal of 0 — the tails are the reason the simulation uses t shocks.</span>}>
            <table className="dt dt--compact">
              <thead><tr><th>Measure</th><th className="is-num">%</th><th className="is-num">$ on capital</th></tr></thead>
              <tbody>
                {D.historicalRisk.filter((h: any) => !h.key.includes('kurtosis')).map((h: any) => (
                  <tr key={h.key}>
                    <td>{labelOf(h.key)}</td>
                    <td className="is-num">{pct(h.value, 2)}</td>
                    <td className="is-num">{money(h.value * D.mandate.capital)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        </div>
      </div>

      <div className="grid grid--split-r" style={{ marginTop: 16 }}>
        <Panel title="Ruin / floor breach" meta={`${D.ruin.length} floors · 3 methods`} flush
          note={<span>The infinite-horizon bound ψ ≤ exp(−Rx) is closed form. The barrier formula is the finite-horizon approximation; the Monte Carlo column is the simulated minimum path.</span>}>
          <table className="dt dt--compact">
            <thead>
              <tr>
                <Th k="floor" sort={sort} onSort={toggle}>Floor</Th>
                <Th k="R" sort={sort} onSort={toggle} num>R</Th>
                <Th k="boundInfinite" sort={sort} onSort={toggle} num>ψ∞ bound</Th>
                <Th k="barrierHorizon" sort={sort} onSort={toggle} num>Barrier</Th>
                <Th k="monteCarlo" sort={sort} onSort={toggle} num>Monte Carlo</Th>
              </tr>
            </thead>
            <tbody>
              {sorted.map((r: any) => (
                <tr key={r.floor}>
                  <td className="is-key">{r.floor}</td>
                  <td className="is-num">{num(r.R, 2)}</td>
                  <td className="is-num">{prob(r.boundInfinite)}</td>
                  <td className="is-num">{prob(r.barrierHorizon)}</td>
                  <td className="is-num" style={{ width: 150 }}>
                    <div className="row" style={{ gap: 8, justifyContent: 'flex-end' }}>
                      <div style={{ width: 60 }}><Bars v={r.monteCarlo} max={1} tone={r.monteCarlo > 0.05 ? 'var(--ochre)' : 'var(--pine)'} /></div>
                      {prob(r.monteCarlo)}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel title="Prospect-theory diagnostic" meta="client suitability, not a target" flush>
          <div className="metrics">
            <Kpi k="PT value" v={num(active.ptValue, 3)} x="value function on return %" tone="neg" />
            <Kpi k="Certainty equivalent" v={pct(active.ptCe, 2)} x="λ 2.25 · α β 0.88" />
          </div>
          <div className="panel__note">
            <span>
              The prospect-theory valuation is negative for every candidate here because losses are weighted more heavily than gains at
              λ = 2.25. It is reported for suitability discussion only — the optimiser does not use it.
            </span>
          </div>
        </Panel>
      </div>

      <div style={{ marginTop: 16 }} className="grid grid--split">
        <Panel title="Portfolio comparison" meta="same risk model, different weights" flush
          actions={<Chip tone="plain">Click a row to make it active</Chip>}>
          <table className="dt dt--compact">
            <thead>
              <tr>
                <th>Portfolio</th>
                <th className="is-num">μ</th><th className="is-num">σ</th><th className="is-num">g</th>
                <th className="is-num">β</th><th className="is-num">Sharpe</th>
                <th className="is-num">CVaR95</th><th className="is-num">P(&lt;100k)</th><th className="is-num">CE</th>
              </tr>
            </thead>
            <tbody>
              {D.comparison.map((c: any) => (
                <tr key={c.name} className="is-clickable" aria-selected={c.name === ctx.objective} onClick={() => ctx.setObjective(c.name)}>
                  <td style={{ fontWeight: c.name === ctx.objective ? 600 : 400 }}>{shortName(c.name)}</td>
                  <td className="is-num">{pct(c.mu, 2)}</td>
                  <td className="is-num">{pct(c.vol, 2)}</td>
                  <td className="is-num">{pct(c.g, 2)}</td>
                  <td className="is-num">{num(c.beta, 2)}</td>
                  <td className="is-num">{num(c.sharpe, 2)}</td>
                  <td className="is-num">{money(c.cvar95)}</td>
                  <td className="is-num">{pct(c.pEndUnder, 1)}</td>
                  <td className="is-num">{c.ptCe === null ? '—' : pct(c.ptCe, 1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>

        <Panel title="Method register" meta="theory_registry.csv" flush
          note={<span>Every formula the pipeline uses, where it lives in the code, and whether it decides a position or only diagnoses one.</span>}>
          <div style={{ maxHeight: 268, overflow: 'auto' }}>
            {D.theory.map((t: any) => (
              <div className="formula" key={t.formula}>
                <div className="formula__f">{t.formula}</div>
                <div className="formula__m">
                  <span>{t.source}</span>
                  <span className="mute">·</span>
                  <em>{t.where}</em>
                  <span className="mute" style={{ marginLeft: 'auto' }}>{t.role}</span>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  )
}

const prob = (v: number) => (v === 0 ? '0.00%' : v < 0.001 ? '<0.10%' : pct(v, 1))

function labelOf(key: string) {
  return key
    .replace('hist_', 'Historical ')
    .replace('_VaR95', ' VaR 95%')
    .replace('_CVaR95', ' CVaR 95%')
    .replace('1d', '1-day')
    .replace(/\d+d/, (m) => `${m.replace('d', '')}-day`)
}
