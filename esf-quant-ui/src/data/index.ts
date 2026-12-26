// Live data from the local ESF Quant API (The code itself/server.py).
// `D` is populated before the app renders (see main.tsx). Nothing is hardcoded here.
export let D: any = null
export const IS_DEMO = false

export async function api(path: string, init?: RequestInit): Promise<any> {
  let res: Response
  try {
    res = await fetch(`/api${path}`, {
      headers: { 'Content-Type': 'application/json' },
      ...init,
    })
  } catch {
    const err: any = new Error('Cannot reach the ESF Quant backend on http://127.0.0.1:8000')
    err.offline = true
    throw err
  }
  const text = await res.text()
  let body: any = null
  try {
    body = text ? JSON.parse(text) : null
  } catch {
    body = text
  }
  if (!res.ok) {
    let msg = body && typeof body === 'object' ? body.detail : body
    if (msg && typeof msg === 'object' && body.errors) msg = body.errors
    if (typeof msg !== 'string') msg = msg ? JSON.stringify(msg) : `${res.status} ${res.statusText}`
    const err: any = new Error(msg)
    err.status = res.status
    err.body = body
    throw err
  }
  return body
}

export async function loadData(): Promise<any> {
  const d = await api('/data')
  D = d
  return d
}
