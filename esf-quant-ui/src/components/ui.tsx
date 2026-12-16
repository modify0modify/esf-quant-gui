import { ReactNode, useEffect, useMemo, useRef, useState } from 'react'

/* ------------------------------------------------------------------ panel */
export function Panel({
  title, meta, children, note, flush, className = '', actions,
}: {
  title?: ReactNode; meta?: ReactNode; children: ReactNode; note?: ReactNode
  flush?: boolean; className?: string; actions?: ReactNode
}) {
  return (
    <section className={`panel ${className}`}>
      {title !== undefined && (
        <header className="panel__head">
          <div className="panel__title">
            <h3>{title}</h3>
            {meta !== undefined && <span className="tick mute">{meta}</span>}
          </div>
          {actions}
        </header>
      )}
      <div className={`panel__body${flush ? ' panel__body--flush' : ''}`}>{children}</div>
      {note !== undefined && <div className="panel__note">{note}</div>}
    </section>
  )
}

/* ---------------------------------------------------------------- metric */
export function Metric({
  label, value, sub, tone, size = '', align,
}: { label: ReactNode; value: ReactNode; sub?: ReactNode; tone?: string; size?: string; align?: 'right' }) {
  return (
    <div className="metric" style={align === 'right' ? { textAlign: 'right' } : undefined}>
      <div className="metric__label lbl">{label}</div>
      <div className={`metric__value ${size} ${tone ?? ''}`}>{value}</div>
      {sub !== undefined && <div className="metric__sub">{sub}</div>}
    </div>
  )
}

export function Kpi({ k, v, x, tone }: { k: ReactNode; v: ReactNode; x?: ReactNode; tone?: string }) {
  return (
    <div className="kpi">
      <div className="kpi__k lbl">{k}</div>
      <div className={`kpi__v ${tone ?? ''}`}>{v}</div>
      {x !== undefined && <div className="kpi__x">{x}</div>}
    </div>
  )
}

/* ------------------------------------------------------------------ chip */
export function Chip({ tone, children, dot }: { tone?: 'pass' | 'fail' | 'warn' | 'plain' | 'live'; children: ReactNode; dot?: boolean }) {
  return (
    <span className={`chip ${tone ? 'chip--' + tone : ''}`}>
      {dot && <i className="chip__dot" />}
      {children}
    </span>
  )
}

/* ------------------------------------------------------------- segmented */
export function Seg({ options, value, onChange, label }: {
  options: { value: string; label: string }[]; value: string; onChange: (v: any) => void; label?: string
}) {
  return (
    <div className="row" role="group" aria-label={label}>
      {label && <span className="filter-lbl">{label}</span>}
      <div className="seg">
        {options.map((o) => (
          <button key={o.value} aria-pressed={value === o.value} onClick={() => onChange(o.value)}>
            {o.label}
          </button>
        ))}
      </div>
    </div>
  )
}

/* ------------------------------------------------------------------ tabs */
export function Tabs({ tabs, value, onChange }: {
  tabs: { value: string; label: string; count?: number }[]; value: string; onChange: (v: any) => void
}) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t.value} role="tab" aria-selected={value === t.value} onClick={() => onChange(t.value)}>
          {t.label}
          {t.count !== undefined && <span className="tabs__count">{t.count}</span>}
        </button>
      ))}
    </div>
  )
}

/* ----------------------------------------------------------------- field */
export function Field({
  label, unit, help, error, children, htmlFor,
}: { label: ReactNode; unit?: ReactNode; help?: ReactNode; error?: ReactNode; children: ReactNode; htmlFor?: string }) {
  return (
    <div className="field">
      <label className="field__label" htmlFor={htmlFor}>
        {label}
        {unit !== undefined && <span className="field__unit">{unit}</span>}
      </label>
      {children}
      {error ? <span className="field__err">{error}</span> : help ? <span className="field__help">{help}</span> : null}
    </div>
  )
}

/* ------------------------------------------------------------ disclosure */
export function Disclosure({ title, count, children, open, onToggle, meta }: {
  title: ReactNode; count?: number; children: ReactNode; open: boolean; onToggle: () => void; meta?: ReactNode
}) {
  return (
    <div className="disc">
      <button className="disc__btn" aria-expanded={open} onClick={onToggle}>
        <Chevron open={open} />
        <h3>{title}</h3>
        {count !== undefined && <span className="tick mute">{count} fields</span>}
        {meta !== undefined && <span className="tick mute" style={{ marginLeft: 'auto' }}>{meta}</span>}
      </button>
      {open && <div className="disc__body">{children}</div>}
    </div>
  )
}

export function Chevron({ open }: { open: boolean }) {
  return (
    <svg className="disc__chev" width="9" height="9" viewBox="0 0 9 9" aria-hidden="true"
      style={{ transform: open ? 'rotate(90deg)' : 'none' }}>
      <path d="M3 1.5 6.5 4.5 3 7.5" fill="none" stroke="currentColor" strokeWidth="1.3" />
    </svg>
  )
}

/* ----------------------------------------------------------------- table */
export type SortState = { key: string; dir: 'asc' | 'desc' } | null

export function useSort<T>(rows: T[], initial: SortState = null) {
  const [sort, setSort] = useState<SortState>(initial)
  const sorted = useMemo(() => {
    if (!sort) return rows
    const get = (o: any, k: string) => k.split('.').reduce((a, c) => (a == null ? a : a[c]), o)
    const copy = [...rows].sort((a, b) => {
      const av = get(a, sort.key)
      const bv = get(b, sort.key)
      if (typeof av === 'string' || typeof bv === 'string')
        return String(av ?? '').localeCompare(String(bv ?? ''))
      return (Number(av) || 0) - (Number(bv) || 0)
    })
    return sort.dir === 'asc' ? copy : copy.reverse()
  }, [rows, sort])
  const toggle = (key: string) =>
    setSort((s) => (s?.key === key ? { key, dir: s.dir === 'asc' ? 'desc' : 'asc' } : { key, dir: 'desc' }))
  return { sorted, sort, toggle }
}
export function Th({
  children,
  k,
  sort,
  onSort,
  num: isNum,
  width,
}: {
  children: ReactNode
  k?: string
  sort?: SortState
  onSort?: (k: string) => void
  num?: boolean
  width?: number
}) {
  const direction =
    k && sort && sort.key === k ? sort.dir : undefined

  return (
    <th
      className={isNum ? 'is-num' : ''}
      style={width ? { width } : undefined}
      aria-sort={
        direction === 'asc'
          ? 'ascending'
          : direction === 'desc'
            ? 'descending'
            : undefined
      }
    >
      {k && onSort ? (
        <button onClick={() => onSort(k)}>
          {children}
          <span className="th-sort">
            {direction === 'asc'
              ? '▲'
              : direction === 'desc'
                ? '▼'
                : ''}
          </span>
        </button>
      ) : (
        children
      )}
    </th>
  )
}

/* ---------------------------------------------------------------- search */
export function Search({ value, onChange, placeholder }: { value: string; onChange: (v: string) => void; placeholder: string }) {
  return (
    <label className="search">
      <svg width="11" height="11" viewBox="0 0 12 12" aria-hidden="true">
        <circle cx="5" cy="5" r="3.6" fill="none" stroke="currentColor" strokeWidth="1.2" />
        <path d="M7.8 7.8 11 11" stroke="currentColor" strokeWidth="1.2" />
      </svg>
      <input value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} aria-label={placeholder} />
    </label>
  )
}

/* ----------------------------------------------------------------- empty */
export function Empty({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="empty">
      <h4>{title}</h4>
      <p>{body}</p>
      {action && <div style={{ marginTop: 12 }}>{action}</div>}
    </div>
  )
}

/* ---------------------------------------------------------------- drawer */
export function Drawer({ open, onClose, children, labelledBy }: {
  open: boolean; onClose: () => void; children: ReactNode; labelledBy?: string
}) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('keydown', onKey)
    ref.current?.querySelector<HTMLElement>('button, [href], input')?.focus()
    return () => document.removeEventListener('keydown', onKey)
  }, [open, onClose])
  if (!open) return null
  return (
    <>
      <div className="drawer-scrim" onClick={onClose} />
      <aside className="drawer" role="dialog" aria-modal="true" aria-labelledby={labelledBy} ref={ref}>
        {children}
      </aside>
    </>
  )
}

/* ----------------------------------------------------------------- toast */
export type Toast = { id: number; tag: string; text: string; tone?: 'warn' }
export function Toasts({ items, onDismiss }: { items: Toast[]; onDismiss: (id: number) => void }) {
  useEffect(() => {
    if (!items.length) return
    const t = setTimeout(() => onDismiss(items[0].id), 4200)
    return () => clearTimeout(t)
  }, [items, onDismiss])
  if (!items.length) return null
  return (
    <div className="toasts" role="status" aria-live="polite">
      {items.map((t) => (
        <div key={t.id} className={`toast ${t.tone === 'warn' ? 'toast--warn' : ''}`}>
          <span className="toast__tag">{t.tag}</span>
          <span>{t.text}</span>
        </div>
      ))}
    </div>
  )
}

/* --------------------------------------------------------------- helpers */
export function Bars({ v, max, tone }: { v: number; max: number; tone?: string }) {
  const w = max > 0 ? Math.max(1, (v / max) * 100) : 0
  return (
    <div className="cellbar" aria-hidden="true">
      <i style={{ width: `${w}%`, background: tone }} />
    </div>
  )
}

export function SectionHead({ title, note, children }: { title: string; note?: string; children?: ReactNode }) {
  return (
    <div className="section-head">
      <div>
        <h2>{title}</h2>
        {note && <p>{note}</p>}
      </div>
      {children}
    </div>
  )
}
