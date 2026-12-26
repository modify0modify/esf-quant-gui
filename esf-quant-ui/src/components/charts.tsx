import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { dayMonth, money, num, pct } from '../lib/format'
import { D } from '../data'

/* Measure the container so charts render at real pixel size rather than being
   scaled viewBoxes (text stays at the size it was designed at). */
export function useMeasure<T extends HTMLElement>() {
  const ref = useRef<T | null>(null)
  const [w, setW] = useState(560)
  useEffect(() => {
    if (!ref.current) return
    const el = ref.current
    const ro = new ResizeObserver((entries) => {
      const width = entries[0]?.contentRect.width
      if (width) setW(Math.max(240, width))
    })
    ro.observe(el)
    setW(Math.max(240, el.clientWidth))
    return () => ro.disconnect()
  }, [])
  return { ref, width: w }
}

const scaler = (d0: number, d1: number, r0: number, r1: number) => (v: number) =>
  r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0)

type Pt = { x: number; y: number }

function pathFrom(pts: Pt[]) {
  return pts.map((p, i) => `${i ? 'L' : 'M'}${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ')
}

function ticks(min: number, max: number, count: number) {
  const out: number[] = []
  for (let i = 0; i <= count; i++) out.push(min + ((max - min) * i) / count)
  return out
}

/* ------------------------------------------------------------- nav path */
export function NavChart({
  points, height = 172, range = 3,
}: { points: { date: string; value: number; bench: number }[]; height?: number; range?: number }) {
  const { ref, width } = useMeasure<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  const CAPITAL = D.mandate.capital
  const data = useMemo(() => points.slice(Math.max(0, points.length - range)), [points, range])
  const m = { l: 48, r: 8, t: 10, b: 18 }
  const iw = Math.max(60, width - m.l - m.r)
  const ih = height - m.t - m.b
  const vals = [...data.flatMap((d) => [d.value, d.bench]), CAPITAL]
  const lo = Math.min(...vals) - (Math.max(...vals) - Math.min(...vals)) * 0.08
  const hi = Math.max(...vals) + (Math.max(...vals) - Math.min(...vals)) * 0.08
  const sx = scaler(0, Math.max(1, data.length - 1), m.l, m.l + iw)
  const sy = scaler(lo, hi, m.t + ih, m.t)

  const linePts = data.map((d, i) => ({ x: sx(i), y: sy(d.value) }))
  const benchPts = data.map((d, i) => ({ x: sx(i), y: sy(d.bench) }))
  const area = `${pathFrom(linePts)} L${(m.l + iw).toFixed(1)} ${(m.t + ih).toFixed(1)} L${m.l} ${(m.t + ih).toFixed(1)} Z`
  const yt = ticks(lo, hi, 3)
  const xIdx = [0, Math.floor((data.length - 1) / 2), data.length - 1]

  const onMove = (e: React.MouseEvent<SVGRectElement>) => {
    const box = e.currentTarget.getBoundingClientRect()
    const rel = ((e.clientX - box.left) / box.width) * (data.length - 1)
    setHover(Math.round(Math.max(0, Math.min(data.length - 1, rel))))
  }
  const hv = hover !== null ? data[hover] : null

  return (
    <div className="chartwrap" ref={ref}>
      <svg className="chart" width={width} height={height} role="img" aria-label="Portfolio value over the last 34 sessions">
        {yt.map((v) => (
          <g key={v}>
            <line className="grid-line" x1={m.l} x2={m.l + iw} y1={sy(v)} y2={sy(v)} />
            <text x={m.l - 7} y={sy(v) + 3} textAnchor="end">{money(v, 0).replace('$', '')}</text>
          </g>
        ))}
        <line x1={m.l} x2={m.l + iw} y1={sy(CAPITAL)} y2={sy(CAPITAL)} stroke="var(--rule-3)" strokeWidth="1" strokeDasharray="1 4" />
        <text x={m.l + iw} y={sy(CAPITAL) - 4} textAnchor="end" style={{ fill: 'var(--ink-3)', fontSize: 9 }}>
          capital
        </text>
        <line className="zero-line" x1={m.l} x2={m.l + iw} y1={m.t + ih} y2={m.t + ih} />
        <path className="area-a" d={area} />
        <path className="series-b" d={pathFrom(benchPts)} />
        <path className="series-a" d={pathFrom(linePts)} />
        {xIdx.map((i) => (
          <text key={i} x={sx(i)} y={height - 4} textAnchor={i === 0 ? 'start' : i === data.length - 1 ? 'end' : 'middle'}>
            {dayMonth(data[i].date)}
          </text>
        ))}
        <rect className="hit" x={m.l} y={m.t} width={iw} height={ih} onMouseMove={onMove} onMouseLeave={() => setHover(null)} />
        {hover !== null && (
          <g>
            <line className="crosshair" x1={sx(hover)} x2={sx(hover)} y1={m.t} y2={m.t + ih} />
            <circle cx={sx(hover)} cy={sy(data[hover].value)} r="2.6" fill="var(--pine)" />
            <circle cx={sx(hover)} cy={sy(data[hover].bench)} r="2.2" fill="var(--surface)" stroke="var(--ink-3)" strokeWidth="1" />
          </g>
        )}
      </svg>
      {hv && (
        <div className="chart-tip" style={{ left: `${sx(hover!)}px`, top: `${sy(hv.value)}px` }}>
          {dayMonth(hv.date)} · {money(hv.value)} · 60/40 {money(hv.bench)}
        </div>
      )}
    </div>
  )
}

/* ------------------------------------------------------- efficient frontier */
export function FrontierChart({
  frontier, portfolios, active, height = 236,
}: {
  frontier: { ret: number; vol: number }[]
  portfolios: { name: string; mu: number; vol: number }[]
  active: string
  height?: number
}) {
  const { ref, width } = useMeasure<HTMLDivElement>()
  const [hover, setHover] = useState<string | null>(null)
  const m = { l: 44, r: 16, t: 12, b: 26 }
  const iw = Math.max(60, width - m.l - m.r)
  const ih = height - m.t - m.b
  const xLo = 0.0905, xHi = 0.1125, yLo = 0.066, yHi = 0.099
  const sx = scaler(xLo, xHi, m.l, m.l + iw)
  const sy = scaler(yLo, yHi, m.t + ih, m.t)
  const inRange = portfolios.filter((p) => p.vol <= xHi + 1e-6 && p.vol >= xLo && p.mu <= yHi && p.mu >= yLo)
  const outRange = portfolios.filter((p) => !inRange.includes(p))
  const line = frontier.map((f) => ({ x: sx(f.vol), y: sy(f.ret) }))

  return (
    <div className="chartwrap" ref={ref}>
      <svg className="chart" width={width} height={height} role="img" aria-label="Efficient frontier with candidate portfolios">
        {ticks(yLo, yHi, 4).map((v) => (
          <g key={'y' + v}>
            <line className="grid-line" x1={m.l} x2={m.l + iw} y1={sy(v)} y2={sy(v)} />
            <text x={m.l - 7} y={sy(v) + 3} textAnchor="end">{pct(v, 1)}</text>
          </g>
        ))}
        {ticks(xLo, xHi, 4).map((v) => (
          <text key={'x' + v} x={sx(v)} y={height - 8} textAnchor="middle">{pct(v, 1)}</text>
        ))}
        <line className="axis-line" x1={m.l} x2={m.l + iw} y1={m.t + ih} y2={m.t + ih} />
        <path d={pathFrom(line)} fill="none" stroke="var(--ink-3)" strokeWidth="1.2" />
        {frontier.map((f, i) => (
          <circle key={i} cx={sx(f.vol)} cy={sy(f.ret)} r="1.5" fill="var(--ink-3)" />
        ))}
        {inRange.map((p) => {
          const isActive = p.name === active
          return (
            <g key={p.name} onMouseEnter={() => setHover(p.name)} onMouseLeave={() => setHover(null)}>
              <circle
                cx={sx(p.vol)} cy={sy(p.mu)} r={isActive ? 5 : 3.6}
                fill={isActive ? 'var(--pine)' : 'var(--surface)'}
                stroke={isActive ? 'var(--pine)' : 'var(--ink-2)'} strokeWidth="1.3" className="pt"
              />
              <text
                x={sx(p.vol) + 8} y={sy(p.mu) + 3}
                style={{ fill: isActive ? 'var(--pine)' : 'var(--ink-2)', fontWeight: isActive ? 500 : 400 }}
              >
                {shortName(p.name)}
              </text>
            </g>
          )
        })}
        <text x={m.l + iw} y={m.t + 8} textAnchor="end">E[vol] →</text>
      </svg>
      {hover && (
        <div className="chart-tip" style={{ left: '50%', top: 0 }}>
          {hover} · {pct(portfolios.find((p) => p.name === hover)?.mu ?? 0, 2)} exp. return
        </div>
      )}
      {outRange.length > 0 && (
        <div className="chartwrap" style={{ marginTop: 6 }}>
          <span className="tick mute">
            Off-scale: {outRange.map((p) => `${shortName(p.name)} ${pct(p.vol, 1)} vol`).join(' · ')}
          </span>
        </div>
      )}
    </div>
  )
}

export const shortName = (n: string) =>
  n.replace('CHOSEN (max growth g)', 'Chosen').replace('Min variance', 'Min var')
    .replace('Max Sharpe', 'Max Sharpe').replace('Equal weight (same names)', 'Equal wt')
    .replace('Naive 60% SPY / 40% defensive', 'Naive 60/40').replace('SPY 100%', 'SPY')

/* ----------------------------------------------------------- distribution */
export function HistChart({ hist, height = 196 }: { hist: any; height?: number }) {
  const { ref, width } = useMeasure<HTMLDivElement>()
  const [hover, setHover] = useState<number | null>(null)
  const buckets: number[] = hist.buckets
  const start: number = hist.start
  const step: number = hist.step
  const m = { l: 40, r: 10, t: 12, b: 24 }
  const iw = Math.max(60, width - m.l - m.r)
  const ih = height - m.t - m.b
  const maxC = Math.max(...buckets)
  const sx = scaler(0, buckets.length, m.l, m.l + iw)
  const hy = (c: number) => m.t + ih - (c / maxC) * ih
  const varLine = hist.mean - hist.var95
  const cvarLine = hist.mean - hist.cvar95
  const xOf = (v: number) => m.l + ((v - start) / (buckets.length * step)) * iw

  return (
    <div className="chartwrap" ref={ref}>
      <svg className="chart" width={width} height={height} role="img" aria-label="Distribution of simulated terminal portfolio value">
        {[0, 0.5, 1].map((f) => (
          <line key={f} className="grid-line" x1={m.l} x2={m.l + iw} y1={m.t + ih * (1 - f)} y2={m.t + ih * (1 - f)} />
        ))}
        {buckets.map((c, i) => {
          const x = sx(i) + 1
          const w = Math.max(1, sx(i + 1) - sx(i) - 2)
          const bad = start + i * step < varLine
          return (
            <rect
              key={i} className="bar" x={x} y={hy(c)} width={w} height={Math.max(0, m.t + ih - hy(c))}
              fill={bad ? 'var(--oxide)' : 'var(--data-2)'} opacity={bad ? 0.82 : 0.72}
              onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}
            />
          )
        })}
        <line className="zero-line" x1={m.l} x2={m.l + iw} y1={m.t + ih} y2={m.t + ih} />
        <line className="marker-line" x1={xOf(varLine)} x2={xOf(varLine)} y1={m.t} y2={m.t + ih} />
        <line className="marker-line" x1={xOf(cvarLine)} x2={xOf(cvarLine)} y1={m.t} y2={m.t + ih} style={{ strokeDasharray: '1 3' }} />
        <line x1={xOf(hist.mean)} x2={xOf(hist.mean)} y1={m.t} y2={m.t + ih} stroke="var(--ink)" strokeWidth="1" />
        <text x={m.l - 6} y={m.t + 4} textAnchor="end">{num(maxC, 0)}</text>
        <text x={m.l - 6} y={m.t + ih} textAnchor="end">0</text>
        <text x={m.l} y={height - 7}>${(start / 1000).toFixed(0)}k</text>
        <text x={m.l + iw} y={height - 7} textAnchor="end">
          ${((start + buckets.length * step) / 1000).toFixed(0)}k
        </text>
        <text x={xOf(varLine)} y={m.t + 10} className="marker-txt" textAnchor="middle">VaR</text>
      </svg>
      {hover !== null && (
        <div className="chart-tip" style={{ left: `${sx(hover + 0.5)}px`, top: `${hy(buckets[hover])}px` }}>
          ${num(start + hover * step, 0)}–${num(start + (hover + 1) * step, 0)} · {buckets[hover]} paths
        </div>
      )}
    </div>
  )
}

/* ---------------------------------------------------------------- drift */
export function DriftChart({ rows, band = 0.03 }: { rows: { key: string; label: string; drift: number }[]; band?: number }) {
  const { ref, width } = useMeasure<HTMLDivElement>()
  const rowH = 30
  const height = rows.length * rowH + 18
  const m = { l: 78, r: 54, t: 6, b: 12 }
  const iw = Math.max(60, width - m.l - m.r)
  const lim = 0.06
  const sx = scaler(-lim, lim, m.l, m.l + iw)
  return (
    <div className="chartwrap" ref={ref}>
      <svg className="chart" width={width} height={height} role="img" aria-label="Sleeve drift against target">
        <rect x={sx(-band)} y={m.t} width={sx(band) - sx(-band)} height={rows.length * rowH}
          fill="rgba(13,79,60,0.07)" />
        <line className="zero-line" x1={sx(0)} x2={sx(0)} y1={m.t} y2={m.t + rows.length * rowH} />
        {[-0.06, -0.03, 0, 0.03, 0.06].map((v) => (
          <text key={v} x={sx(v)} y={height - 2} textAnchor="middle">{v === 0 ? '0' : (v > 0 ? '+' : '−') + Math.abs(v * 100) + '%'}</text>
        ))}
        {rows.map((r, i) => {
          const y = m.t + i * rowH + rowH / 2
          const w = Math.abs(sx(r.drift) - sx(0))
          const inside = Math.abs(r.drift) <= band
          return (
            <g key={r.key}>
              <text x={m.l - 10} y={y + 3} textAnchor="end" style={{ fill: 'var(--ink-2)', fontSize: 10 }}>
                {r.label}
              </text>
              <rect
                x={r.drift >= 0 ? sx(0) : sx(r.drift)} y={y - 4} width={Math.max(1, w)} height={8}
                fill={inside ? 'var(--data-2)' : 'var(--ochre)'} className="bar"
              />
              <text x={sx(r.drift) + (r.drift >= 0 ? 7 : -7)} y={y + 3} textAnchor={r.drift >= 0 ? 'start' : 'end'}
                style={{ fill: inside ? 'var(--ink-2)' : 'var(--ochre)' }}>
                {(r.drift > 0 ? '+' : r.drift < 0 ? '−' : '') + Math.abs(r.drift * 100).toFixed(1)}%
              </text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}

/* ------------------------------------------------------------ composition */
export const SLEEVE_COLOR: Record<string, string> = {
  defensive: 'var(--data-2)',
  core: 'var(--data-1)',
  thematic: 'var(--data-3)',
}
export const SLEEVE_LABEL: Record<string, string> = { defensive: 'Defensive', core: 'Core', thematic: 'Thematic' }

export function SleeveStrip({
  values, targets, showTargets = true,
}: { values: Record<string, number>; targets?: Record<string, number>; showTargets?: boolean }) {
  const keys = ['defensive', 'core', 'thematic']
  const total = keys.reduce((a, k) => a + (values[k] ?? 0), 0) || 1
  let cum = 0
  const marks: { k: string; at: number }[] = []
  if (showTargets && targets) {
    keys.forEach((k) => {
      marks.push({ k, at: cum * 100 })
      cum += targets[k] ?? 0
    })
  }
  return (
    <div className="strip" role="img" aria-label="Sleeve composition against mandate targets">
      {keys.map((k) => (
        <div
          key={k} className="strip__seg"
          style={{ flex: `0 0 ${((values[k] ?? 0) / total) * 100}%`, background: SLEEVE_COLOR[k] }}
          title={`${SLEEVE_LABEL[k]} ${pct(values[k] ?? 0, 1)} of portfolio`}
        >
          <span>{pct(values[k] ?? 0, 1)}</span>
        </div>
      ))}
      {marks.map((mk) => (
        <span
          key={mk.k} className="strip__target" style={{ left: `${mk.at}%` }}
          title={`${SLEEVE_LABEL[mk.k]} target ${pct(targets![mk.k] ?? 0, 0)}`}
        />
      ))}
    </div>
  )
}
