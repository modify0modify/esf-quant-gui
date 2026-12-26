"""Local API server for ESF Quant.

Bridges the existing quantitative engine (this directory) to the React interface:
serves the latest pipeline results, runs the pipeline as a background job with real
stage status, recomputes the daily monitor, and persists configuration and holdings.

    python server.py            (default http://127.0.0.1:8000, --port to change)
"""
import argparse
import json
import os
import threading
import time
import traceback

import numpy as np
import pandas as pd
import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

import api_payload
import config as C
import fundamentals
import monitor as monitor_mod
import pipeline
import settings

SNAPSHOT = C.CACHE_DIR / "api_snapshot.json"

STATE_LOCK = threading.Lock()
JOB = {
    "state": "idle",          # idle | running | done | error
    "stage": None,            # index of the stage currently running / last completed
    "stageCount": len(pipeline.STAGE_DEFS),
    "log": [],
    "error": None,
    "startedAt": None,
    "finishedAt": None,
    "durationMs": None,
    "refresh": False,
}
SNAPSHOT_DATA = {"payload": None, "monitor": None, "monitorError": None}

app = FastAPI(title="ESF Quant API", version="1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5180", "http://127.0.0.1:5180"],
    allow_methods=["*"], allow_headers=["*"],
)


# --------------------------------------------------------------------- snapshot persistence
def _save_snapshot():
    if SNAPSHOT_DATA["payload"] is None:
        return
    SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
    tmp = SNAPSHOT.with_suffix(".tmp")
    tmp.write_text(api_payload.dumps(SNAPSHOT_DATA), encoding="utf-8")
    tmp.replace(SNAPSHOT)


def _load_snapshot():
    if SNAPSHOT.exists():
        try:
            d = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
            if d.get("payload"):
                SNAPSHOT_DATA.update(d)
                JOB["state"] = "done"
                JOB["stage"] = JOB["stageCount"]
                p = d["payload"].get("pipeline") or {}
                JOB["finishedAt"] = p.get("lastRun")
                JOB["durationMs"] = p.get("durationMs")
                JOB["log"] = p.get("log") or []
                return True
        except Exception:
            pass
    return False


# --------------------------------------------------------------------- pipeline job
def _run_job(refresh):
    try:
        res = pipeline.execute(refresh=refresh, no_charts=True,
                               log=lambda m: JOB["log"].append(str(m)),
                               progress=lambda i, detail: JOB.update(stage=i + 1))
        payload = api_payload.build(res)
        with STATE_LOCK:
            SNAPSHOT_DATA["payload"] = api_payload.clean(payload)
            JOB["durationMs"] = res["durationMs"]
            JOB["finishedAt"] = res["finishedAt"]
        # monitor is computed from the fresh tickets; network failures here must not lose the run
        try:
            mon = monitor_mod.run(force=False)
            SNAPSHOT_DATA["monitor"] = api_payload.clean(mon)
            SNAPSHOT_DATA["monitorError"] = None
        except Exception as e:
            SNAPSHOT_DATA["monitor"] = None
            SNAPSHOT_DATA["monitorError"] = str(e)
        SNAPSHOT_DATA["payload"]["monitor"] = SNAPSHOT_DATA["monitor"]
        SNAPSHOT_DATA["payload"]["monitorError"] = SNAPSHOT_DATA["monitorError"]
        _save_snapshot()
        with STATE_LOCK:
            JOB["state"] = "done"
            JOB["stage"] = JOB["stageCount"]
    except Exception as e:
        with STATE_LOCK:
            JOB["state"] = "error"
            JOB["error"] = str(e)
        JOB["log"].append(f"ERROR: {e}")
        traceback.print_exc()


def start_job(refresh=False):
    with STATE_LOCK:
        if JOB["state"] == "running":
            return False
        JOB.update(state="running", stage=0, log=[], error=None, startedAt=time.strftime("%Y-%m-%dT%H:%M:%S"),
                   finishedAt=None, durationMs=None, refresh=bool(refresh))
    threading.Thread(target=_run_job, args=(bool(refresh),), daemon=True, name="pipeline").start()
    return True


# --------------------------------------------------------------------- endpoints
@app.get("/api/health")
def health():
    return {"ok": True, "time": time.strftime("%Y-%m-%dT%H:%M:%S")}


@app.get("/api/status")
def status():
    with STATE_LOCK:
        out = dict(JOB)
    out["hasData"] = SNAPSHOT_DATA["payload"] is not None
    out["stages"] = (SNAPSHOT_DATA["payload"] or {}).get("pipeline", {}).get("stages", [])
    return out


@app.post("/api/pipeline/run")
async def pipeline_run(request: Request):
    try:
        body = await request.json() if await request.body() else {}
    except Exception:
        body = {}
    ok = start_job(bool(body.get("refresh")))
    if not ok:
        raise HTTPException(status_code=409, detail="A pipeline run is already in progress.")
    return JSONResponse({"started": True}, status_code=202)


@app.get("/api/data")
def data():
    p = SNAPSHOT_DATA["payload"]
    if p is None:
        raise HTTPException(status_code=503, detail="No pipeline results yet. Run the pipeline first.")
    out = dict(p)
    out["config"] = settings.groups()
    out["configLog"] = settings.load_log()
    out["monitor"] = SNAPSHOT_DATA["monitor"]
    out["monitorError"] = SNAPSHOT_DATA["monitorError"]
    return JSONResponse(out)


@app.get("/api/monitor")
def monitor_get(refresh: bool = Query(False)):
    if refresh:
        return monitor_refresh()
    if SNAPSHOT_DATA["monitor"] is None:
        if SNAPSHOT_DATA["monitorError"]:
            raise HTTPException(status_code=503, detail=SNAPSHOT_DATA["monitorError"])
        try:
            mon = monitor_mod.run(force=False)
            SNAPSHOT_DATA["monitor"] = api_payload.clean(mon)
            SNAPSHOT_DATA["monitorError"] = None
            if SNAPSHOT_DATA["payload"] is not None:
                SNAPSHOT_DATA["payload"]["monitor"] = SNAPSHOT_DATA["monitor"]
                SNAPSHOT_DATA["payload"]["monitorError"] = None
            _save_snapshot()
        except Exception as e:
            SNAPSHOT_DATA["monitorError"] = str(e)
            raise HTTPException(status_code=503, detail=str(e))
    return JSONResponse(SNAPSHOT_DATA["monitor"])


@app.post("/api/monitor/refresh")
def monitor_refresh():
    try:
        mon = monitor_mod.run(force=True)
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Monitor refresh failed: {e}")
    SNAPSHOT_DATA["monitor"] = api_payload.clean(mon)
    SNAPSHOT_DATA["monitorError"] = None
    if SNAPSHOT_DATA["payload"] is not None:
        SNAPSHOT_DATA["payload"]["monitor"] = SNAPSHOT_DATA["monitor"]
        SNAPSHOT_DATA["payload"]["monitorError"] = None
    _save_snapshot()
    return JSONResponse(SNAPSHOT_DATA["monitor"])


@app.get("/api/config")
def config_get():
    errs = settings.validate(settings.current_values())
    return {"groups": settings.groups(), "log": settings.load_log(), "errors": errs}


@app.put("/api/config")
async def config_put(request: Request):
    body = await request.json()
    changes = body.get("changes") if isinstance(body, dict) else None
    if not isinstance(changes, dict) or not changes:
        raise HTTPException(status_code=400, detail="Body must be {changes: {KEY: value}}.")
    unknown = sorted(set(changes) - set(settings.current_values()))
    if unknown:
        raise HTTPException(status_code=400, detail=f"Unknown setting(s): {', '.join(unknown)}")
    try:
        ok, errors, groups, info = settings.save(changes)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    if not ok:
        return JSONResponse({"ok": False, "errors": errors}, status_code=422)
    return {"ok": True, "groups": groups, "log": settings.load_log(), "changed": info["changed"],
            "backup": info["backup"],
            "note": "Written to config.py (backup in data/backups/). Rerun the pipeline to apply to results."}


@app.post("/api/config/backup")
def config_backup():
    name = settings.backup()
    return {"ok": True, "file": name}


@app.get("/api/holdings")
def holdings_get():
    hp = C.DATA_DIR / "holdings.csv"
    rows = []
    if hp.exists():
        try:
            h = pd.read_csv(hp)
            for _, r in h.iterrows():
                if str(r.get("ticker", "")).upper() == "CASH":
                    continue
                rows.append({"ticker": str(r["ticker"]).upper(), "shares": int(r["shares"])})
        except Exception:
            pass
    return {"holdings": rows, "file": str(hp)}


@app.put("/api/holdings")
async def holdings_put(request: Request):
    body = await request.json()
    h = body.get("holdings") if isinstance(body, dict) else None
    cash = body.get("cash", 0) if isinstance(body, dict) else 0
    if not isinstance(h, dict) or not h:
        raise HTTPException(status_code=400, detail="Body must be {holdings: {TICKER: shares}, cash: number}.")
    rows = []
    for t, sh in h.items():
        try:
            sh = int(round(float(sh)))
        except Exception:
            raise HTTPException(status_code=400, detail=f"Invalid share count for {t}.")
        if sh < 0:
            raise HTTPException(status_code=400, detail=f"Negative share count for {t}.")
        rows.append({"ticker": str(t).upper().strip(), "shares": sh})
    try:
        cash = float(cash)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid cash value.")
    if cash < 0:
        raise HTTPException(status_code=400, detail="Cash cannot be negative.")
    rows.append({"ticker": "CASH", "shares": round(cash, 2)})
    out = pd.DataFrame(rows)
    out.to_csv(C.DATA_DIR / "holdings.csv", index=False)
    # the monitor snapshot is now stale relative to the saved book
    SNAPSHOT_DATA["monitorError"] = "Holdings were changed after the last monitor snapshot — refresh the monitor."
    return {"ok": True, "rows": len(rows) - 1, "file": "data/holdings.csv"}


@app.get("/api/securities/search")
def securities_search(q: str = Query("", min_length=0)):
    """Search the configured universe (curated ETFs and stocks)."""
    import data as data_mod
    frame = data_mod.build_universe()
    qq = q.strip().upper()
    if qq:
        frame = frame[frame["ticker"].str.contains(qq, regex=False) |
                       frame["mission"].str.upper().str.contains(qq, regex=False)]
    out = [{"ticker": r["ticker"], "kind": r["kind"], "sleeve": r["sleeve"],
            "mission": r["mission"], "curated": bool(r["curated"])}
           for _, r in frame.head(50).iterrows()]
    return {"results": out, "total": int(len(frame))}


@app.get("/api/securities/{ticker}")
def securities_detail(ticker: str):
    """Validate a ticker and return live metadata: last price, history length, fundamentals."""
    t = ticker.strip().upper()
    if not t or len(t) > 12 or not all(ch.isalnum() or ch in ".-^" for ch in t):
        raise HTTPException(status_code=400, detail="Invalid ticker format.")
    import data as data_mod
    try:
        close, volume = data_mod.download_prices([t, "SPY"], force=False, cache_name="prices_lookup")
        if t not in close.columns or close[t].dropna().empty:
            close, volume = data_mod.download_prices([t, "SPY"], force=True, cache_name="prices_lookup")
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Price provider error: {e}")
    if t not in close.columns or close[t].dropna().empty:
        raise HTTPException(status_code=404, detail=f"No price history returned for '{t}'. The symbol may be invalid or unsupported.")
    px = close[t].dropna()
    close_ff = close.ffill(limit=5)
    rets = close_ff[t].pct_change().dropna()
    spy = close_ff["SPY"].pct_change().dropna() if "SPY" in close_ff.columns else None
    beta = (float(rets.tail(252).cov(spy.tail(252)) / spy.tail(252).var())
            if spy is not None and len(rets) > 30 and spy.tail(252).var() > 0 else None)
    fund = None
    try:
        f = fundamentals.fetch([t], universe=data_mod.build_universe(), prices=px)
        rec = f.iloc[0].to_dict()
        fund = {k: (None if isinstance(v, float) and np.isnan(v) else v) for k, v in rec.items()}
    except Exception:
        fund = None
    return {
        "ticker": t, "lastPrice": round(float(px.iloc[-1]), 2),
        "lastBar": pd.Timestamp(px.index[-1]).date().isoformat(),
        "observations": int(len(px)), "firstBar": pd.Timestamp(px.index[0]).date().isoformat(),
        "annVol1y": round(float(rets.tail(252).std() * np.sqrt(C.TRADING_DAYS)), 4) if len(rets) > 30 else None,
        "beta1y": round(beta, 3) if beta is not None else None,
        "sma200Gap": round(float(px.iloc[-1] / close_ff[t].tail(C.SMA_DAYS).mean() - 1), 4) if len(px) >= 50 else None,
        "fundamentals": fund,
        "source": "Yahoo Finance via yfinance (daily adjusted close)",
    }


@app.on_event("startup")
def on_startup():
    loaded = _load_snapshot()
    print(f"[esf] snapshot loaded={loaded}; holdings={'yes' if (C.DATA_DIR / 'holdings.csv').exists() else 'no'}")
    if not loaded:
        print("[esf] no snapshot yet — starting a pipeline run in the background")
        start_job(refresh=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default=os.environ.get("ESF_API_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("ESF_API_PORT", "8000")))
    args = ap.parse_args()
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
