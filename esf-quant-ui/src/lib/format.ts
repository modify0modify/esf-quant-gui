/* Formatting helpers — one place, so every number in the interface reads the same. */

const nf = (dp: number) =>
  new Intl.NumberFormat('en-US', { minimumFractionDigits: dp, maximumFractionDigits: dp })

export const num = (v: number | null | undefined, dp = 2): string =>
  v === null || v === undefined || Number.isNaN(v) ? '—' : nf(dp).format(v)

export const money = (v: number | null | undefined, dp = 0): string =>
  v === null || v === undefined || Number.isNaN(v) ? '—' : '$' + nf(dp).format(v)

export const pct = (v: number | null | undefined, dp = 1): string =>
  v === null || v === undefined || Number.isNaN(v) ? '—' : nf(dp).format(v * 100) + '%'

export const pctRaw = (v: number | null | undefined, dp = 1): string =>
  v === null || v === undefined || Number.isNaN(v) ? '—' : nf(dp).format(v) + '%'

export const signedPct = (v: number | null | undefined, dp = 2): string => {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  const s = (v > 0 ? '+' : v < 0 ? '−' : '') + nf(dp).format(Math.abs(v) * 100) + '%'
  return s
}

export const signedMoney = (v: number | null | undefined, dp = 0): string => {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  return (v > 0 ? '+' : v < 0 ? '−' : '') + '$' + nf(dp).format(Math.abs(v))
}

/** Large dollar volumes: $59.4M, $1.61B */
export const vol = (v: number | null | undefined): string => {
  if (v === null || v === undefined || Number.isNaN(v)) return '—'
  if (v >= 1e9) return '$' + nf(2).format(v / 1e9) + 'B'
  if (v >= 1e6) return '$' + nf(1).format(v / 1e6) + 'M'
  if (v >= 1e3) return '$' + nf(0).format(v / 1e3) + 'k'
  return money(v, 0)
}

export const sign = (v: number | null | undefined): string =>
  v === null || v === undefined || Number.isNaN(v) ? '' : v > 0 ? 'pos' : v < 0 ? 'neg' : ''

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

export const dayMonth = (iso: string): string => {
  const d = new Date(iso + 'T00:00:00')
  return `${d.getDate()} ${MONTHS[d.getMonth()]}`
}

export const timestamp = (iso: string): string => {
  const d = new Date(iso)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()} · ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export const duration = (ms: number): string =>
  ms < 1000 ? `${ms} ms` : ms < 60000 ? `${(ms / 1000).toFixed(1)} s` : `${(ms / 60000).toFixed(1)} min`

export const titleCase = (s: string): string => s.charAt(0).toUpperCase() + s.slice(1)

export const clamp = (v: number, lo: number, hi: number): number => Math.min(hi, Math.max(lo, v))
