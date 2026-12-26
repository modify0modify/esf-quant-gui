"""Turn a pipeline result into the JSON payload the interface consumes.

Mirrors the shape of the former demonstration dataset (esf-quant-ui/src/data/demo.json)
so the existing pages render live results without redesign. Every value is derived from
the current pipeline run: no hardcoded financial numbers.
"""
import datetime as dt
import json

import numpy as np
import pandas as pd

import config as C


def _r(v, n=4):
    try:
        x = float(v)
    except Exception:
        return None
    return None if (np.isnan(x) or np.isinf(x)) else round(x, n)


def _hist(end, var, cvar, capital):
    end = np.asarray(end, float)
    lo, hi = float(end.min()), float(end.max())
    step = (hi - lo) / 20 if hi > lo else 1.0
    counts, edges = np.histogram(end, bins=20, range=(lo, lo + step * 20))
    return {"step": round(float(step), 2), "start": round(float(lo), 2),
            "buckets": [int(c) for c in counts],
            "mean": int(round(float(end.mean()))), "var95": int(round(float(var))),
            "cvar95": int(round(float(cvar))), "pLoss": _r(float((end < capital).mean()), 4)}


def _nav(res):
    """Trailing portfolio value path (chosen weights, daily rebalanced returns) vs naive 60/40."""
    rets = res["rets"]
    w = res["w"]
    names = [t for t in w.index if t in rets.columns]
    port = (rets[names] * w[names]).sum(axis=1)
    meta = res["meta"]
    dn = [t for t in w.index if meta.at[t, "sleeve"] == "defensive" and t in rets.columns]
    naive = 0.6 * rets["SPY"] + 0.4 * rets[dn].mean(axis=1)
    n = 60
    p = port.tail(n).fillna(0.0)
    b = naive.tail(n).reindex(p.index).fillna(0.0)
    pv = C.CAPITAL * (1 + p).cumprod()
    bv = C.CAPITAL * (1 + b).cumprod()
    start_val = float(pv.iloc[0])
    out = [{"date": pd.Timestamp(d).date().isoformat(), "value": round(float(v), 2),
            "bench": round(float(bv.loc[d]), 2)} for d, v in pv.items()]
    # normalise so the path starts at the capital base
    if start_val > 0:
        s = C.CAPITAL / start_val
        for row in out:
            row["value"] = round(row["value"] * s, 2)
            row["bench"] = round(row["bench"] * s, 2)
    return out


def build(res):
    sc, table, comp, ruin, hist, fr = res["sc"], res["table"], res["comp"], res["ruin"], res["hist"], res["frontier"]
    gr = res["gate_report"]
    pool = res["pool"]
    shortlist = res["shortlist"]

    tickets = [{
        "ticker": t["ticker"], "side": t["side"], "shares": int(t["shares"]),
        "refPrice": _r(t["ref_price"], 2), "limitPrice": _r(t["limit_price"], 2),
        "estCost": _r(t["est_cost"], 2), "targetW": _r(t["target_w"], 4), "actualW": _r(t["actual_w"], 4),
        "sleeve": t["sleeve"], "kind": t["kind"], "mission": t["mission"],
        "score": _r(t["score"], 2), "rank": t["rank"], "beta": _r(t["beta"], 3),
        "annVol": _r(t["ann_vol"], 3), "stability": _r(t["stability"], 2),
        "nextEarnings": t["next_earnings"] if t["next_earnings"] not in ("", None) else None,
        "checks": t["checks"] if t["checks"] not in ("", None) else None,
        "rationale": t["rationale"],
    } for _, t in table.iterrows()]

    gate = []
    for tk, g in gr.iterrows():
        gate.append({
            "ticker": tk, "kind": g["kind"], "sleeve": g["sleeve"], "mission": g["mission"],
            "name": "" if pd.isna(g.get("name")) else str(g.get("name")),
            "sector": "" if pd.isna(g.get("sector")) else str(g.get("sector")),
            "status": g["status"], "shortlisted": bool(g["shortlisted"]),
            "reasons": "" if pd.isna(g["reasons"]) else g["reasons"],
            "adv": _r(g.get("adv"), 2), "annVol": _r(g.get("ann_vol"), 4), "kurt": _r(g.get("kurt"), 4),
            "beta": _r(g.get("beta"), 4), "mom121": _r(g.get("mom_12_1"), 4),
            "sma200Gap": _r(g.get("sma200_gap"), 4), "maxDd1y": _r(g.get("max_dd_1y"), 4),
            "lastPrice": _r(g.get("last_price"), 2), "roe": _r(g.get("roe"), 4), "de": _r(g.get("de"), 4),
            "divYield": _r(g.get("div_yield"), 4), "expense": _r(g.get("expense"), 4),
            "coverage": _r(g.get("coverage"), 4), "payout": _r(g.get("payout"), 4),
            "profitMargin": _r(g.get("profit_margin"), 4),
            "fundamentalSource": "" if pd.isna(g.get("source")) else str(g.get("source")),
            "fundamentalAsOf": "" if pd.isna(g.get("as_of")) else str(g.get("as_of")),
        })

    short = []
    for tk in shortlist:
        s = pool.loc[tk]
        short.append({
            "ticker": tk, "sleeve": s["sleeve"], "kind": s["kind"], "mission": s["mission"],
            "name": "" if pd.isna(s.get("name")) else str(s.get("name")),
            "score": _r(s["score"], 3), "rank": int(s["rank_in_group"]), "groupSize": int(s["group_size"]),
            "stability": _r(s["stability"], 2), "annVol": _r(s["ann_vol"], 4), "beta": _r(s["beta"], 3),
            "gateSummary": s["gate_summary"],
        })

    mu, beta = res["mu"], res["beta"]
    mu_beta = [{"ticker": t, "mu": _r(mu.get(t), 4), "beta": _r(beta.get(t), 3)} for t in res["names"]]

    comparison = []
    for name, row in comp.iterrows():
        comparison.append({
            "name": name, "mu": _r(row["mu"], 4), "vol": _r(row["vol"], 4), "g": _r(row["g"], 4),
            "beta": _r(row["beta"], 4), "sharpe": _r(row["sharpe"], 4),
            "expEndValue": _r(row["exp_end_value"], 2), "var95": _r(row["VaR95_$"], 0),
            "cvar95": _r(row["CVaR95_$"], 0), "gbmCvar95": _r(row["GBM_CVaR95_$"], 0),
            "pEndUnder": _r(row["P(end<100k)"], 4), "ptValue": _r(row["PT_value"], 4),
            "ptCe": _r(row["PT_certainty_equiv_%"], 4),
        })

    ruin_rows = [{
        "floor": x["floor"], "R": _r(x["R"], 2), "boundInfinite": _r(x["bound_infinite_horizon"], 4),
        "barrierHorizon": _r(x["barrier_formula_horizon"], 6), "monteCarlo": _r(x["monte_carlo_t"], 4),
    } for _, x in ruin.iterrows()]

    hist_risk = [{"key": k, "value": _r(v, 6)} for k, v in hist.items()]

    frontier = [{"ret": _r(x["ret"], 4), "vol": _r(x["vol"], 4)} for _, x in fr.iterrows()] if len(fr) else []

    theory = [{"formula": t[0], "source": t[1], "where": t[2], "role": t[3]} for t in T_REGISTRY()]

    evals = res["evals"]
    chosen = evals["CHOSEN (max growth g)"]
    mc_hist = _hist(chosen["_end"], chosen["VaR95_$"], chosen["CVaR95_$"], C.CAPITAL)
    mc_hists = {}
    for name, ev in evals.items():
        mc_hists[name] = _hist(ev["_end"], ev["VaR95_$"], ev["CVaR95_$"], C.CAPITAL)

    mandate = {
        "capital": C.CAPITAL, "start": C.START_DATE, "end": C.END_DATE,
        "horizonDays": C.HORIZON_DAYS, "tradingDays": C.TRADING_DAYS,
        "sleeveTarget": dict(C.SLEEVE_TARGET), "driftBand": C.DRIFT_BAND, "optTol": C.OPT_TOL,
        "betaLo": C.BETA_LO, "betaHi": C.BETA_HI, "betaTarget": C.BETA_TARGET,
        "minN": C.MIN_N, "maxN": C.MAX_N, "minW": C.MIN_W, "rf": C.RF, "erp": C.ERP,
        "maxW": {f"{s}/{k}": v for (s, k), v in C.MAX_W.items()},
    }

    universe = {
        "defensiveEtf": list(C.DEFENSIVE_ETFS.keys()), "coreEtf": list(C.CORE_ETFS.keys()),
        "thematicEtf": list(C.THEMATIC_ETFS.keys()), "thematicStock": list(C.THEMATIC_STOCKS.keys()),
        "coreStock": list(C.CORE_STOCKS),
        "excludeKeywords": list(C.EXCLUDE_KEYWORDS), "blacklist": sorted(C.BLACKLIST),
    }

    fail_by_reason = {}
    for r in gate:
        if r["status"] == "FAIL":
            for part in [x.strip() for x in r["reasons"].split(";") if x.strip()]:
                fail_by_reason[part] = fail_by_reason.get(part, 0) + 1
    top = sorted(fail_by_reason.items(), key=lambda kv: -kv[1])[:1]

    counts = {s: int(sum(1 for t in tickets if t["sleeve"] == s)) for s in C.SLEEVE_TARGET}
    stages = res["stages"]
    pipeline = {
        "lastRun": res["finishedAt"], "durationMs": res["durationMs"],
        "candidates": int(len(gr)), "passedGates": int(len(pool)),
        "shortlisted": int(len(shortlist)), "positions": int(len(tickets)),
        "stages": stages, "log": res["log"], "outputs": res["outputs"],
        "preflight": res["preflight"], "dataRefresh": bool(res.get("refresh")),
    }

    ticket_lookup = {t["ticker"]: t for t in tickets}
    info = res["info_stats"]
    meta = {
        "generated": res["finishedAt"], "label": "Live data",
        "lastBar": res["last_bar"], "priceProvider": "Yahoo Finance (yfinance, auto-adjusted daily close)",
        "fundamentalsProvider": info["source"], "fundamentalsAsOf": info.get("as_of"),
        "frequency": "daily end-of-day (delayed)", "currency": "USD",
        "retrieval": res["finishedAt"], "cacheHours": C.CACHE_HOURS, "infoTtlDays": C.INFO_TTL_DAYS,
        "fundamentalsTickers": info["tickers"],
    }

    return {
        "meta": meta, "mandate": mandate, "tickets": tickets, "gateReport": gate, "shortlist": short,
        "muBeta": mu_beta, "comparison": comparison, "ruin": ruin_rows, "historicalRisk": hist_risk,
        "frontier": frontier, "theory": theory, "mcHist": mc_hist, "mcHists": mc_hists,
        "navSeries": _nav(res), "pipeline": pipeline, "universe": universe,
        "riskParams": {"paths": C.MC_PATHS, "tDof": C.T_DOF, "seed": C.SEED, "cvarAlpha": C.CVAR_ALPHA},
        "ticketLookup": ticket_lookup,
        "monitor": None, "config": None,
    }


def T_REGISTRY():
    import theory
    return theory.REGISTRY


def clean(obj):
    """NaN/Inf/numpy -> JSON-safe."""
    if isinstance(obj, dict):
        return {str(k): clean(v) for k, v in obj.items() if not str(k).startswith("_")}
    if isinstance(obj, (list, tuple)):
        return [clean(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return None if (f != f or f in (float("inf"), float("-inf"))) else f
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, dt.datetime, dt.date)):
        return obj.isoformat()
    return obj


def dumps(obj):
    return json.dumps(clean(obj), allow_nan=False)
