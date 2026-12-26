"""Builds src/data/demo.json from a sample pipeline run's CSV outputs.

Demonstration data only: the numbers are copied from one archived run of the
original pipeline so the interface shows its real schema and density. Nothing
here is computed by the frontend.

    python tools/build_demo_data.py [path-to-outputs-dir]
"""
import csv, json, math, os, random, sys
from datetime import date, timedelta

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "tests", "fixtures", "demo.json")
DEFAULT_SRC = os.path.join(HERE, "..", "..", "The code itself", "outputs")
SRC = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_SRC


def read(name):
    with open(os.path.join(SRC, name), encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def f(v):
    try:
        x = float(v)
        return None if x != x else x
    except Exception:
        return None


def r(v, n=4):
    x = f(v)
    return None if x is None else round(x, n)


tickets = read("trade_tickets.csv")
gate = read("gate_report.csv")
short = read("shortlist.csv")
mub = read("mu_beta.csv")
comp = read("comparison.csv")
ruin = read("ruin_table.csv")
hist = read("historical_risk.csv")
theory = read("theory_registry.csv")

out = {"meta": {"generated": "2026-12-14T16:20:00", "label": "Demonstration data"}}

out["mandate"] = {
    "capital": 100000.0, "start": "2026-12-14", "end": "2026-12-31",
    "horizonDays": 13, "tradingDays": 252,
    "sleeveTarget": {"defensive": 0.40, "core": 0.45, "thematic": 0.15},
    "driftBand": 0.03, "optTol": 0.01,
    "betaLo": 0.50, "betaHi": 0.65, "betaTarget": 0.57,
    "minN": 12, "maxN": 18, "minW": 0.02,
    "maxW": {"defensive/etf": 0.20, "core/etf": 0.25, "core/stock": 0.06,
             "thematic/etf": 0.10, "thematic/stock": 0.05},
}

out["tickets"] = [{
    "ticker": t["ticker"], "side": t["side"], "shares": int(t["shares"]),
    "refPrice": r(t["ref_price"], 2), "limitPrice": r(t["limit_price"], 2),
    "estCost": r(t["est_cost"], 2), "targetW": r(t["target_w"], 4), "actualW": r(t["actual_w"], 4),
    "sleeve": t["sleeve"], "kind": t["kind"], "mission": t["mission"],
    "score": r(t["score"], 2), "rank": t["rank"], "beta": r(t["beta"], 3),
    "annVol": r(t["ann_vol"], 3), "stability": r(t["stability"], 2),
    "nextEarnings": t["next_earnings"] or None, "checks": t["checks"] or None,
    "rationale": t["rationale"],
} for t in tickets]

GATE_KEYS = {
    "ticker": "ticker", "kind": "kind", "sleeve": "sleeve", "mission": "mission", "name": "name",
    "sector": "sector", "status": "status", "shortlisted": "shortlisted", "reasons": "reasons",
    "adv": "adv", "ann_vol": "annVol", "kurt": "kurt", "beta": "beta", "mom_12_1": "mom121",
    "sma200_gap": "sma200Gap", "max_dd_1y": "maxDd1y", "last_price": "lastPrice",
    "roe": "roe", "de": "de", "div_yield": "divYield", "expense": "expense",
    "coverage": "coverage", "payout": "payout", "profit_margin": "profitMargin",
}
NUMERIC = {"adv", "ann_vol", "kurt", "beta", "mom_12_1", "sma200_gap", "max_dd_1y", "last_price",
           "roe", "de", "div_yield", "expense", "coverage", "payout", "profit_margin"}
out["gateReport"] = []
for g in gate:
    row = {}
    for k, v in GATE_KEYS.items():
        row[v] = (r(g[k], 4) if k in NUMERIC else g[k])
    row["shortlisted"] = g["shortlisted"] == "True"
    out["gateReport"].append(row)

out["shortlist"] = [{
    "ticker": s["ticker"], "sleeve": s["sleeve"], "kind": s["kind"], "mission": s["mission"],
    "name": s["name"], "score": r(s["score"], 3), "rank": int(float(s["rank_in_group"])),
    "groupSize": int(float(s["group_size"])), "stability": r(s["stability"], 2),
    "annVol": r(s["ann_vol"], 4), "beta": r(s["beta"], 3), "gateSummary": s["gate_summary"],
} for s in short]

out["muBeta"] = [{"ticker": m["Ticker"], "mu": r(m["mu"], 4), "beta": r(m["beta"], 3)} for m in mub]

out["comparison"] = [{
    "name": c[""], "mu": r(c["mu"]), "vol": r(c["vol"]), "g": r(c["g"]), "beta": r(c["beta"]),
    "sharpe": r(c["sharpe"]), "expEndValue": r(c["exp_end_value"], 2), "var95": r(c["VaR95_$"], 0),
    "cvar95": r(c["CVaR95_$"], 0), "gbmCvar95": r(c["GBM_CVaR95_$"], 0),
    "pEndUnder": r(c["P(end<100k)"]), "ptValue": r(c["PT_value"]), "ptCe": r(c["PT_certainty_equiv_%"]),
} for c in comp]

out["ruin"] = [{
    "floor": x["floor"], "R": r(x["R"], 2), "boundInfinite": r(x["bound_infinite_horizon"], 4),
    "barrierHorizon": r(x["barrier_formula_horizon"], 6), "monteCarlo": r(x["monte_carlo_t"], 4),
} for x in ruin]

out["historicalRisk"] = [{"key": h[""], "value": r(h["0"], 6)} for h in hist]

# Efficient frontier: 15 solved points from the archived workbook.
out["frontier"] = [
    {"ret": 0.071701, "vol": 0.092101}, {"ret": 0.072651, "vol": 0.092111},
    {"ret": 0.073601, "vol": 0.092148}, {"ret": 0.074551, "vol": 0.092203},
    {"ret": 0.075501, "vol": 0.092291}, {"ret": 0.076451, "vol": 0.092432},
    {"ret": 0.077401, "vol": 0.092620}, {"ret": 0.078351, "vol": 0.092854},
    {"ret": 0.079301, "vol": 0.093149}, {"ret": 0.080251, "vol": 0.093428},
    {"ret": 0.081201, "vol": 0.093759}, {"ret": 0.082151, "vol": 0.094674},
    {"ret": 0.083101, "vol": 0.095596}, {"ret": 0.084051, "vol": 0.096227},
    {"ret": 0.085001, "vol": 0.096227},
]

out["theory"] = [{"formula": t["formula"], "source": t["source"], "where": t["where_in_code"],
                  "role": t["role"]} for t in theory]

# ---------------------------------------------------------------- demo-only shape data
rnd = random.Random(42)

# Terminal-value histogram for the 13-day Student-t Monte Carlo (shape only).
mu, vol, days = 0.0836, 0.0965, 13
step = 800.0
bins = [96000 + i * step for i in range(20)]
counts = [0] * (len(bins) - 1)
for _ in range(6000):
    # unit-variance Student-t(5) draw: standard normal over sqrt(chi2(nu)/nu)
    z = rnd.gauss(0, 1) / math.sqrt(rnd.gammavariate(2.5, 2.0) / 5)
    end = 100000 * math.exp((mu - vol * vol / 2) * days / 252 + z * vol * math.sqrt(days / 252))
    i = int((end - bins[0]) // step)
    if 0 <= i < len(counts):
        counts[i] += 1
out["mcHist"] = {
    "step": step, "start": bins[0],
    "buckets": counts,
    "mean": 100438, "var95": 3114, "cvar95": 4044, "pLoss": 0.4243,
}

# 34 business-day NAV path (portfolio vs naive 60/40 benchmark), ending at the runway value.
days_seq, d, val, bench = [], date(2026, 10, 28), 100000.0, 100000.0
for i in range(34):
    while d.weekday() >= 5:
        d += timedelta(days=1)
    val *= 1 + rnd.gauss(0.00035, 0.0011)
    bench *= 1 + rnd.gauss(0.00028, 0.0016)
    days_seq.append({"date": d.isoformat(), "value": round(val, 2), "bench": round(bench, 2)})
    d += timedelta(days=1)
scale = 100437.54 / days_seq[-1]["value"]
for p in days_seq:
    p["value"] = round(p["value"] * scale, 2)
    p["bench"] = round(p["bench"] * scale * 0.9992, 2)
out["navSeries"] = days_seq

# Daily monitor snapshot: holdings from the ticket list, with a plausible intraday drift.
holdings = []
for t in out["tickets"]:
    drift = rnd.gauss(0.0006, 0.006)
    price = round(t["refPrice"] * (1 + drift), 2)
    mv = round(price * t["shares"], 2)
    realvol = t["annVol"]
    fc = round(realvol * rnd.uniform(0.82, 1.62), 4)
    ratio = round(fc / realvol, 2)
    below = rnd.random() < (0.3 if t["sleeve"] != "defensive" else 0.12)
    spike = ratio > 1.5
    status = "TRIM" if (spike and below) else ("WATCH" if spike else "OK")
    holdings.append({
        "ticker": t["ticker"], "sleeve": t["sleeve"], "kind": t["kind"], "shares": t["shares"],
        "price": price, "value": mv, "beta": t["beta"], "forecastVol": fc, "realisedVol": realvol,
        "spikeRatio": ratio, "below200d": below, "status": status,
        "pnl": round(price / t["refPrice"] - 1, 4),
    })
total = round(sum(h["value"] for h in holdings), 2)
cash = round(100000 - sum(t["estCost"] for t in out["tickets"]), 2)
for h in holdings:
    h["weight"] = round(h["value"] / (total + cash), 4)
sleeve_actual = {}
for h in holdings:
    sleeve_actual[h["sleeve"]] = round(sleeve_actual.get(h["sleeve"], 0) + h["value"] / (total + cash), 4)
out["monitor"] = {
    "asOf": "2026-12-15", "value": total, "cash": cash,
    "pnl": round((total + cash) / 100000 - 1, 4),
    "beta": 0.503, "forecastVol": 0.1032, "realisedVol": 0.0965, "model": "GARCH(1,1)-t",
    "holdings": holdings,
    "sleeveActual": sleeve_actual,
    "alerts": [
        {"level": "warn", "text": "ICLN volatility forecast 1.48x its realised level and price below the 200-day average — trim candidate."},
        {"level": "info", "text": "Core sleeve at 45.3% against a 45.0% target; inside the +/-3% drift band."},
        {"level": "info", "text": "Portfolio beta 0.50 sits on the lower edge of the 0.50–0.65 mandate band."},
    ],
}

out["pipeline"] = {
    "lastRun": "2026-12-14T16:20:00", "durationMs": 184_320, "candidates": 120, "passedGates": 61,
    "shortlisted": 30, "positions": 12,
    "stages": [
        {"id": 1, "key": "data", "label": "Universe & prices", "detail": "120 candidates · 3y daily history",
         "status": "done", "ms": 41_200},
        {"id": 2, "key": "screen", "label": "Hard gates", "detail": "61 pass · 19 fail on liquidity",
         "status": "done", "ms": 22_900},
        {"id": 3, "key": "select", "label": "Score & de-duplicate", "detail": "30 shortlisted · 200 noise draws",
         "status": "done", "ms": 18_400},
        {"id": 4, "key": "estimate", "label": "Estimate μ, Σ, β", "detail": "Ledoit-Wolf δ 0.142 · 504 obs",
         "status": "done", "ms": 6_100},
        {"id": 5, "key": "optimize", "label": "Optimise portfolio", "detail": "max g · 12 positions · β 0.50",
         "status": "done", "ms": 12_700},
        {"id": 6, "key": "risk", "label": "Risk & ruin", "detail": "20,000 paths · t(5) · CVaR $4,044",
         "status": "done", "ms": 74_500},
        {"id": 7, "key": "tickets", "label": "Trade tickets", "detail": "12 tickets · $97.9k deployed",
         "status": "done", "ms": 8_520},
    ],
}

# ---------------------------------------------------------------- configuration groups
out["config"] = {
    "mandate": [
        {"key": "CAPITAL", "label": "Capital", "group": "Mandate", "type": "money", "value": 100000,
         "unit": "USD", "help": "Starting money for the competition window."},
        {"key": "START_DATE", "label": "Start date", "type": "date", "value": "2026-12-14", "group": "Mandate"},
        {"key": "END_DATE", "label": "End date", "type": "date", "value": "2026-12-31", "group": "Mandate"},
        {"key": "HORIZON_DAYS", "label": "Horizon", "type": "int", "value": 13, "unit": "trading days",
         "help": "Trading days simulated by the risk engine."},
        {"key": "SLEEVE_DEF", "label": "Defensive target", "type": "pct", "value": 0.40, "group": "Mandate"},
        {"key": "SLEEVE_CORE", "label": "Core target", "type": "pct", "value": 0.45, "group": "Mandate"},
        {"key": "SLEEVE_THEME", "label": "Thematic target", "type": "pct", "value": 0.15, "group": "Mandate"},
        {"key": "DRIFT_BAND", "label": "Drift band", "type": "pct", "value": 0.03, "unit": "±",
         "help": "Sleeve drift that triggers rebalancing."},
        {"key": "OPT_TOL", "label": "Optimiser tolerance", "type": "pct", "value": 0.01, "unit": "±",
         "help": "How far the optimiser may land from a sleeve target."},
        {"key": "BETA_LO", "label": "Beta floor", "type": "dec", "value": 0.50},
        {"key": "BETA_HI", "label": "Beta ceiling", "type": "dec", "value": 0.65},
        {"key": "BETA_TARGET", "label": "Beta target", "type": "dec", "value": 0.57},
    ],
    "positions": [
        {"key": "MIN_N", "label": "Minimum holdings", "type": "int", "value": 12},
        {"key": "MAX_N", "label": "Maximum holdings", "type": "int", "value": 18},
        {"key": "MIN_W", "label": "Minimum weight", "type": "pct", "value": 0.02},
        {"key": "MAX_W_DEF", "label": "Defensive ETF cap", "type": "pct", "value": 0.20},
        {"key": "MAX_W_CORE_ETF", "label": "Core ETF cap", "type": "pct", "value": 0.25},
        {"key": "MAX_W_CORE_STK", "label": "Core stock cap", "type": "pct", "value": 0.06},
        {"key": "MAX_W_THEME_ETF", "label": "Thematic ETF cap", "type": "pct", "value": 0.10},
        {"key": "MAX_W_THEME_STK", "label": "Thematic stock cap", "type": "pct", "value": 0.05},
    ],
    "returns": [
        {"key": "RF", "label": "Risk-free rate", "type": "pct", "value": 0.0435,
         "help": "Current 3-month T-bill yield, as a decimal."},
        {"key": "ERP", "label": "Equity risk premium", "type": "pct", "value": 0.05,
         "help": "Usual range 4–6%. Move in steps of no more than ±1%."},
        {"key": "DEF_PREMIUM", "label": "Defensive premium", "type": "pct", "value": 0.005},
        {"key": "W_CAPM", "label": "CAPM weight", "type": "dec", "value": 0.60,
         "help": "Weight on CAPM against the shrunk historical mean."},
        {"key": "MOM_TILT", "label": "Momentum tilt", "type": "pct", "value": 0.01,
         "help": "Return tilt per z-score of 12–1 month momentum. Zero disables momentum."},
    ],
    "data": [
        {"key": "PRICE_HISTORY", "label": "Price history", "type": "text", "value": "3y"},
        {"key": "EST_WINDOW", "label": "Estimation window", "type": "int", "value": 504, "unit": "days"},
        {"key": "CACHE_HOURS", "label": "Cache lifetime", "type": "int", "value": 12, "unit": "hours"},
        {"key": "INFO_SLEEP", "label": "Fundamentals sleep", "type": "dec", "value": 0.4, "unit": "s"},
        {"key": "MAX_FUNDAMENTAL_FETCH", "label": "Max fundamental fetches", "type": "int", "value": 120},
        {"key": "MIN_COVERAGE", "label": "Minimum coverage", "type": "pct", "value": 0.98},
    ],
    "gates": [
        {"key": "MIN_ADV_STK", "label": "Min ADV — stock", "type": "money", "value": 25000000},
        {"key": "MIN_ADV_ETF", "label": "Min ADV — ETF", "type": "money", "value": 1000000},
        {"key": "VOL_CAP_DEF", "label": "Vol cap — defensive", "type": "pct", "value": 0.09},
        {"key": "VOL_CAP_CORE_ETF", "label": "Vol cap — core ETF", "type": "pct", "value": 0.22},
        {"key": "VOL_CAP_CORE_STK", "label": "Vol cap — core stock", "type": "pct", "value": 0.32},
        {"key": "VOL_CAP_THEME", "label": "Vol cap — thematic", "type": "pct", "value": 0.42},
        {"key": "MAX_KURT", "label": "Max excess kurtosis", "type": "dec", "value": 12.0},
        {"key": "MIN_ROE_CORE", "label": "Min ROE — core", "type": "pct", "value": 0.08},
        {"key": "MAX_DE", "label": "Max debt / equity", "type": "dec", "value": 2.5},
        {"key": "MIN_YIELD_CORE", "label": "Min dividend yield", "type": "pct", "value": 0.01},
        {"key": "MAX_PAYOUT", "label": "Max payout ratio", "type": "pct", "value": 0.85},
    ],
    "selection": [
        {"key": "SHORTLIST_DEF", "label": "Shortlist — defensive", "type": "int", "value": 8},
        {"key": "SHORTLIST_CORE_ETF", "label": "Shortlist — core ETF", "type": "int", "value": 3},
        {"key": "SHORTLIST_CORE_STK", "label": "Shortlist — core stock", "type": "int", "value": 12},
        {"key": "DEDUP_DEF", "label": "De-dup ρ — defensive", "type": "dec", "value": 0.995},
        {"key": "DEDUP_CORE", "label": "De-dup ρ — core", "type": "dec", "value": 0.85},
        {"key": "STABILITY_DRAWS", "label": "Stability draws", "type": "int", "value": 200},
        {"key": "STABILITY_NOISE", "label": "Stability noise", "type": "pct", "value": 0.20},
    ],
    "risk": [
        {"key": "MC_PATHS", "label": "Monte Carlo paths", "type": "int", "value": 20000},
        {"key": "T_DOF", "label": "Student-t degrees of freedom", "type": "int", "value": 5,
         "help": "Lower means fatter tails and more conservative risk numbers."},
        {"key": "SEED", "label": "Seed", "type": "int", "value": 42, "help": "Keep fixed for reproducibility."},
        {"key": "CVAR_ALPHA", "label": "CVaR confidence", "type": "pct", "value": 0.95},
        {"key": "PT_LAMBDA", "label": "Loss aversion λ", "type": "dec", "value": 2.25},
    ],
    "monitor": [
        {"key": "GARCH_SPIKE", "label": "Volatility alarm", "type": "dec", "value": 1.5, "unit": "× realised",
         "help": "Forecast-to-realised ratio that raises an alarm."},
        {"key": "EWMA_LAMBDA", "label": "EWMA λ", "type": "dec", "value": 0.94},
        {"key": "SMA_DAYS", "label": "Trend line", "type": "int", "value": 200, "unit": "days"},
    ],
    "platform": [
        {"key": "STRICT_PLATFORM", "label": "Strict simulator platform", "type": "bool", "value": False,
         "help": "Restrict the universe to ETFs confirmed tradable on the simulator."},
        {"key": "BLOCKED", "label": "Blocked tickers", "type": "text", "value": "",
         "help": "Comma separated. Tickers the simulator rejected; add and rerun."},
    ],
}

out["universe"] = {
    "defensiveEtf": ["BGRN", "SUSB", "EAGG", "SUSC", "GRNB", "VCEB"],
    "coreEtf": ["ESGU", "SUSL", "USSG", "DSI", "ESGV", "SUSA"],
    "thematicEtf": ["ICLN", "QCLN", "TAN", "PHO", "CGW", "GRID", "VEGI"],
    "thematicStock": ["NEE", "FSLR", "ENPH", "CWEN", "ORA", "AWK", "XYL", "WTRG", "PNR", "WMS",
                      "VLTO", "ECL", "ETN", "PWR", "HUBB", "AYI", "TT", "DE", "CTVA", "AGCO"],
    "excludeKeywords": ["oil & gas", "coal", "tobacco", "aerospace & defense", "casino",
                        "gambling", "gas utilities", "cigarette"],
    "blacklist": ["XOM", "CVX", "COP", "OXY", "MO", "PM", "BTI", "LMT", "RTX", "NOC", "GD",
                  "LVS", "WYNN", "MGM", "CZR", "DKNG"],
}

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(out, fh, indent=1)
print("wrote", os.path.abspath(OUT), os.path.getsize(OUT), "bytes")
