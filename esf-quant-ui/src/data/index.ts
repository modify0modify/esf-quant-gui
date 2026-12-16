// Demonstration data. Copied from one archived run of the original pipeline so the
// interface shows the real schema and density. Nothing here is computed in the browser.
// Regenerate with: python tools/build_demo_data.py
import raw from './demo.json'

export const D: any = raw as any
export const IS_DEMO = true
