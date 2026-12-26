import { useMemo, useState } from 'react'
import type { Ctx } from '../App'
import { D, api } from '../data'
import { Panel, Chip, Field, Disclosure, Kpi, Search } from '../components/ui'
import { pct, num, money, timestamp } from '../lib/format'

type Setting = { key: string; label: string; type: string; value: any; unit?: string; help?: string; group: string }
type Groups = Record<string, Setting[]>

const GROUP_ORDER = ['mandate', 'positions', 'returns', 'data', 'gates', 'selection', 'risk', 'monitor', 'platform']
const GROUP_TITLE: Record<string, string> = {
  mandate: 'Mandate & window',
  positions: 'Position rules',
  returns: 'Return assumptions',
  data: 'Data & caching',
  gates: 'Hard gates',
  selection: 'Selection & scoring',
  risk: 'Risk model',
  monitor: 'Monitor',
  platform: 'Platform & blocklist',
}
const GROUP_HINT: Record<string, string> = {
  mandate: 'Capital, competition window, sleeve targets, drift band and the beta range.',
  positions: 'Invalidate these combinations before running: MIN_N × MIN_W must stay at or below 100%.',
  returns: 'The main recalibration levers. Change one at a time and rerun the tests.',
  data: 'Download window, estimation window and cache behaviour.',
  gates: 'What gets filtered out before scoring. Loosen one gate at a time, in small steps.',
  selection: 'How many names reach the optimiser per bucket and how heavily each factor counts.',
  risk: 'Monte Carlo size, tail shape and the fixed seed.',
  monitor: 'Daily alarm thresholds and trend line.',
  platform: 'Simulator constraints and rejected tickers.',
}

const asDraft = (groups: Groups) => {
  const out: Record<string, any> = {}
  Object.entries(groups).forEach(([g, items]) =>
    items.forEach((s) => {
      out[`${g}.${s.key}`] = s.type === 'pct' ? +(s.value * 100).toFixed(4) : s.value
    }),
  )
  return out
}

export default function Configuration({ ctx }: { ctx: Ctx }) {
  const groups = D.config as Groups
  const initial = useMemo(() => asDraft(groups), [groups])
  const [draft, setDraft] = useState<Record<string, any>>(initial)
  const [open, setOpen] = useState<string[]>(['mandate'])
  const [log, setLog] = useState<any[]>(() => D.configLog ?? [])
  const [saving, setSaving] = useState(false)
  const [q, setQ] = useState('')

  const changed = Object.keys(draft).filter((k) => draft[k] !== initial[k])
  const dirty = changed.length > 0

  const errors = useMemo(() => {
    const e: Record<string, string> = {}
    const g = (path: string) => Number(draft[path])
    const sleeveSum = g('mandate.SLEEVE_DEF') + g('mandate.SLEEVE_CORE') + g('mandate.SLEEVE_THEME')
    if (Math.abs(sleeveSum - 100) > 0.01) {
      ;['SLEEVE_DEF', 'SLEEVE_CORE', 'SLEEVE_THEME'].forEach((k) => {
        e[`mandate.${k}`] = `Sleeve targets sum to ${sleeveSum.toFixed(1)}% — must be exactly 100%.`
      })
    }
    const minN = g('positions.MIN_N'), minW = g('positions.MIN_W')
    if (minN * minW > 100) e['positions.MIN_W'] = `MIN_N × MIN_W = ${(minN * minW).toFixed(1)}% exceeds 100%.`
    const maxN = g('positions.MAX_N')
    if (maxN * minW > 100) e['positions.MAX_N'] = `MAX_N × MIN_W = ${(maxN * minW).toFixed(1)}% exceeds 100%.`
    if (minN > maxN) e['positions.MIN_N'] = 'Minimum holdings cannot exceed the maximum.'
    const lo = g('mandate.BETA_LO'), hi = g('mandate.BETA_HI'), t = g('mandate.BETA_TARGET')
    if (!(lo < t && t < hi)) e['mandate.BETA_TARGET'] = 'Keep BETA_LO < BETA_TARGET < BETA_HI.'
    if (!(lo < hi)) e['mandate.BETA_HI'] = 'The ceiling must be above the floor.'
    const tol = g('mandate.OPT_TOL')
    if (tol >= g('mandate.DRIFT_BAND')) e['mandate.OPT_TOL'] = 'Keep the optimiser tolerance well below the drift band.'
    if (g('returns.RF') > 20) e['returns.RF'] = 'Risk-free rate looks wrong — enter a percentage, not basis points.'
    if (g('mandate.HORIZON_DAYS') > 60) e['mandate.HORIZON_DAYS'] = 'Horizon exceeds the competition window.'
    return e
  }, [draft])

  const set = (path: string, v: any) => setDraft((d) => ({ ...d, [path]: v }))

  const rows = useMemo(() => {
    let items = GROUP_ORDER.map((g) => ({ g, items: groups[g] }))
    if (q.trim()) {
      const qq = q.trim().toLowerCase()
      items = items
        .map(({ g, items: its }) => ({ g, items: its.filter((s) => (s.label + s.key).toLowerCase().includes(qq)) }))
        .filter((x) => x.items.length)
    }
    return items
  }, [groups, q])

  const save = async () => {
    const changes: Record<string, any> = {}
    changed.forEach((path) => {
      const [g, k] = path.split('.')
      const s = groups[g].find((x) => x.key === k)!
      const v = draft[path]
      if (s.type === 'pct') changes[k] = Number(v) / 100
      else if (s.type === 'int') changes[k] = Math.round(Number(v))
      else if (s.type === 'money' || s.type === 'dec') changes[k] = Number(v)
      else changes[k] = v
    })
    setSaving(true)
    try {
      await api('/config', { method: 'PUT', body: JSON.stringify({ changes }) })
      ctx.toast(
        'Config saved',
        `${changed.length} setting${changed.length > 1 ? 's' : ''} written to config.py (backup saved in data/backups/). Rerun the pipeline to apply them to results.`,
      )
      await ctx.reload()
    } catch (e: any) {
      const errs = e.body && typeof e.body === 'object' ? e.body.errors : null
      const detail = errs ? Object.values(errs).join(' ') : e.message || String(e)
      ctx.toast('Config rejected', detail, 'warn')
    } finally {
      setSaving(false)
    }
  }

  const backup = async () => {
    try {
      const r = await api('/config/backup', { method: 'POST' })
      ctx.toast('Backup written', `Saved a copy of config.py to data/backups/${r.file}.`)
    } catch (e: any) {
      ctx.toast('Backup failed', e.message || String(e), 'warn')
    }
  }

  return (
    <div className="view">
      <div className="view__lede">
        <div>
          <h2 className="view__heading">Configuration</h2>
          <p className="view__desc">
            Every parameter in the system lives in one file, and behaviour changes come from here rather than from the analysis code.
            Percentages are entered as percentages and stored as decimals behind the interface.
          </p>
        </div>
        <div className="row">
          <Search value={q} onChange={setQ} placeholder="Find a setting" />
          <button className="btn" onClick={backup}>
            Back up config.py
          </button>
        </div>
      </div>

      <div className="grid grid--split">
        <div className="panel">
          <div className="panel__head">
            <div className="panel__title"><h3>Settings</h3><span className="tick mute">{groups ? Object.values(groups).flat().length : 0} parameters</span></div>
            <div className="row" style={{ gap: 6 }}>
              <button className="btn btn--sm btn--ghost" onClick={() => setOpen(GROUP_ORDER)}>Expand all</button>
              <button className="btn btn--sm btn--ghost" onClick={() => setOpen([])}>Collapse</button>
            </div>
          </div>
          <div>
            {rows.map(({ g, items }) => (
              <Disclosure
                key={g}
                title={GROUP_TITLE[g]}
                count={items.length}
                meta={Object.keys(errors).some((k) => k.startsWith(g + '.')) ? <Chip tone="fail">Needs attention</Chip> : undefined}
                open={open.includes(g) || !!q.trim()}
                onToggle={() => setOpen((o) => (o.includes(g) ? o.filter((x) => x !== g) : [...o, g]))}
              >
                <p className="field__help" style={{ marginBottom: 10 }}>{GROUP_HINT[g]}</p>
                <div className="cfg-grid">
                  {items.map((s) => {
                    const path = `${g}.${s.key}`
                    const err = errors[path]
                    return (
                      <SettingField
                        key={path} s={s} value={draft[path]} error={err}
                        onChange={(v) => set(path, v)}
                      />
                    )
                  })}
                </div>
              </Disclosure>
            ))}
            {rows.length === 0 && <div className="empty"><h4>No setting matches</h4><p>Try a shorter term, or a group name such as “gates”.</p></div>}
          </div>
        </div>

        <div className="stack">
          <Panel title="Feasibility" meta="live on the draft" flush>
            <div className="metrics">
              <Kpi
                k="Sleeve sum" v={pct((Number(draft['mandate.SLEEVE_DEF']) + Number(draft['mandate.SLEEVE_CORE']) + Number(draft['mandate.SLEEVE_THEME'])) / 100, 0)}
                x="must equal 100%" tone={Math.abs(Number(draft['mandate.SLEEVE_DEF']) + Number(draft['mandate.SLEEVE_CORE']) + Number(draft['mandate.SLEEVE_THEME']) - 100) > 0.01 ? 'neg' : 'pos'}
              />
              <Kpi
                k="MIN_N × MIN_W" v={pct((Number(draft['positions.MIN_N']) * Number(draft['positions.MIN_W'])) / 100, 0)}
                x="must stay ≤ 100%" tone={Number(draft['positions.MIN_N']) * Number(draft['positions.MIN_W']) > 100 ? 'neg' : 'pos'}
              />
            </div>
            <div className="alert-list">
              <div className={`alert alert--${Object.keys(errors).length ? 'bad' : 'info'}`}>
                <i className="alert__mark" style={Object.keys(errors).length ? undefined : { background: 'var(--pine)' }} />
                <span>
                  {Object.keys(errors).length
                    ? `${Object.keys(errors).length} constraint${Object.keys(errors).length > 1 ? 's' : ''} would make the run fail. The optimiser would either error out or ignore the constraint.`
                    : 'All feasibility checks pass on the current draft.'}
                </span>
              </div>
              <div className="alert alert--info">
                <i className="alert__mark" />
                <span>Tests depend on some of these values. Rerun <span className="mono">python -m unittest discover tests -v</span> after saving.</span>
              </div>
            </div>
          </Panel>

          <Panel title="Change log" meta="append-only" flush
            note={<span>Date, who, setting, old value, new value, reason and whether the tests passed — recorded before the rebuild.</span>}>
            <table className="dt dt--compact">
              <thead><tr><th>Date</th><th>Setting</th><th className="is-num">Old</th><th className="is-num">New</th><th>Tests</th></tr></thead>
              <tbody>
                {log.map((l, i) => (
                  <tr key={i}>
                    <td className="mute">{l.date}</td>
                    <td className="is-key">{l.setting}</td>
                    <td className="is-num mute">{l.from}</td>
                    <td className="is-num">{l.to}</td>
                    <td><Chip tone={l.tests === 'pass' ? 'pass' : 'warn'}>{l.tests === 'pass' ? 'Pass' : 'Not run'}</Chip></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Panel>
        </div>
      </div>

      {dirty && (
        <div className="dirtybar">
          <span className="lbl">{changed.length} unsaved change{changed.length > 1 ? 's' : ''}</span>
          <span className="tick" style={{ color: '#cfd3cb' }}>{changed.map((c) => c.split('.')[1]).join(' · ')}</span>
          <span style={{ marginLeft: 'auto' }} />
          <button className="btn btn--sm" onClick={() => setDraft(initial)}>Discard</button>
          <button className="btn btn--sm btn--primary" onClick={save} disabled={Object.keys(errors).length > 0 || saving}>
            {Object.keys(errors).length ? 'Fix constraints first' : saving ? 'Saving…' : 'Save changes'}
          </button>
        </div>
      )}

      <div style={{ marginTop: 18 }} className="panel">
        <div className="panel__head"><div className="panel__title"><h3>Recalibration rhythm</h3></div>
          <span className="tick mute">from the operations guide</span>
        </div>
        <div className="panel__body">
          <div className="grid grid--3" style={{ gap: 0 }}>
            {[
              ['Level 1 · quick refresh', 'Any time, 10 minutes. Look up the 3-month bill yield, set RF, rerun the tests and the pipeline, then read the sanity checks.'],
              ['Level 2 · mid-window', 'Only if holdings fail gates or the book is far from target. Back up config, update RF, reset CAPITAL to the live value, set HORIZON_DAYS to the days remaining.'],
              ['Level 3 · structural', 'Before a new competition and with the owner. Re-examine ERP, W_CAPM, MOM_TILT and EST_WINDOW one at a time and watch how far the weights move.'],
            ].map(([t, b], i) => (
              <div key={t} style={{ padding: '2px 16px 4px', borderLeft: i === 0 ? 0 : '1px solid var(--rule)' }}>
                <div className="lbl" style={{ marginBottom: 6 }}>{t}</div>
                <p style={{ fontSize: 12, lineHeight: 1.55, color: 'var(--ink-2)' }}>{b}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}

function SettingField({ s, value, onChange, error }: { s: Setting; value: any; onChange: (v: any) => void; error?: string }) {
  const id = `f-${s.key}`
  if (s.type === 'bool') {
    return (
      <div className="field" style={{ alignSelf: 'end' }}>
        <label className="check" htmlFor={id}>
          <input id={id} type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} />
          {s.label}
        </label>
        {s.help && <span className="field__help">{s.help}</span>}
      </div>
    )
  }
  return (
    <Field
      label={s.label} htmlFor={id}
      unit={s.type === 'pct' ? '%' : s.type === 'money' ? 'USD' : s.unit}
      help={error || s.help}
      error={error ? ' ' : undefined}
    >
      {s.type === 'money' ? (
        <div className="field__prefix">
          <span>$</span>
          <input
            id={id} className="input" type="number" step={1000} value={value}
            onChange={(e) => onChange(Number(e.target.value))}
          />
        </div>
      ) : (
        <input
          id={id}
          className={`input ${error ? 'input--invalid' : ''}`}
          type={s.type === 'date' ? 'date' : s.type === 'text' ? 'text' : 'number'}
          step={s.type === 'pct' ? 0.01 : s.type === 'dec' ? 0.001 : 1}
          value={value ?? ''}
          onChange={(e) => onChange(s.type === 'text' || s.type === 'date' ? e.target.value : Number(e.target.value))}
          aria-invalid={!!error}
          aria-describedby={error ? `${id}-err` : undefined}
        />
      )}
      {error && <span className="field__err" id={`${id}-err`}>{error}</span>}
    </Field>
  )
}
