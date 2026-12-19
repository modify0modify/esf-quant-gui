"""Fundamental data access layer.

Primary path: Yahoo Finance quoteSummary through `yfinance` (the original provider).
Fallback: SEC EDGAR XBRL company facts (official, free, no key). The fallback is used
automatically when Yahoo's quoteSummary endpoint is unreachable or requires cookies
that cannot be obtained (yfinance then returns empty "info" records).

Every record carries its `source` and `as_of` (latest SEC fiscal period end, or the
retrieval date for Yahoo). Values are cached in data/cache/fundamentals.json for
C.INFO_TTL_DAYS. Missing values stay NaN - they are never replaced by zero.
"""
import datetime as dt
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import config as C

SEC_TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SEC_FACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json"
SEC_SUBMISSIONS_URL = "https://data.sec.gov/submissions/CIK{cik:010d}.json"
SEC_DIR = C.CACHE_DIR / "sec"
FUND_CACHE = C.CACHE_DIR / "fundamentals.json"

COLUMNS = ["name", "sector", "industry", "roe", "profit_margin", "de", "payout",
           "rev_growth", "mktcap", "div_yield", "expense", "source", "as_of"]

# Revenue tags in order of preference (most specific first).
REVENUE_TAGS = ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
                "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
                "SalesRevenueGoodsNet", "RegulatedAndUnregulatedOperatingRevenue"]
NET_INCOME_TAGS = ["NetIncomeLoss", "ProfitLoss"]
EQUITY_TAGS = ["StockholdersEquity",
               "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"]
LIAB_TAGS = ["Liabilities"]
ASSET_TAGS = ["Assets"]
DPS_TAGS = ["CommonStockDividendsPerShareDeclared", "CommonStockDividendsPerShareCashPaid"]
EPS_TAGS = ["EarningsPerShareDiluted", "EarningsPerShareBasic"]

# SIC major group -> sector label. Industry keeps the SEC's own SIC description.
SIC_SECTORS = [
    (100, 999, "Consumer Staples"), (1000, 1399, "Energy"), (1400, 1499, "Materials"),
    (1500, 1799, "Industrials"), (2000, 2199, "Consumer Staples"),
    (2200, 2399, "Consumer Discretionary"), (2400, 2799, "Materials"),
    (2800, 2833, "Materials"), (2834, 2836, "Health Care"), (2837, 2899, "Materials"),
    (2900, 2999, "Energy"), (3000, 3399, "Materials"), (3400, 3599, "Industrials"),
    (3600, 3699, "Information Technology"), (3700, 3799, "Industrials"),
    (3800, 3899, "Health Care"), (3900, 3999, "Consumer Discretionary"),
    (4000, 4799, "Industrials"), (4800, 4899, "Telecommunication Services"),
    (4900, 4999, "Utilities"), (5000, 5199, "Industrials"),
    (5200, 5999, "Consumer Discretionary"), (6000, 6199, "Financials"),
    (6200, 6299, "Financials"), (6300, 6499, "Financials"), (6500, 6599, "Real Estate"),
    (6700, 6799, "Financials"), (7000, 7299, "Consumer Discretionary"),
    (7300, 7369, "Industrials"), (7370, 7379, "Information Technology"),
    (7380, 7999, "Industrials"), (8000, 8099, "Health Care"), (8100, 8999, "Industrials"),
    (9000, 9999, "Other"),
]


def sic_sector(sic):
    try:
        code = int(str(sic).strip())
    except Exception:
        return ""
    for lo, hi, name in SIC_SECTORS:
        if lo <= code <= hi:
            return name
    return ""


def _sec_headers():
    ua = os.environ.get("SEC_USER_AGENT") or "ESF-Quant-GUI/1.0 research@example.com"
    return {"User-Agent": ua, "Accept-Encoding": "gzip, deflate", "Accept": "application/json"}


def _fresh(path, hours):
    return path.exists() and (time.time() - path.stat().st_mtime) / 3600 < hours


def _get_json(url, cache_path=None, force=False, timeout=30):
    import requests
    if cache_path is not None and not force and _fresh(cache_path, C.INFO_TTL_DAYS * 24):
        return json.loads(cache_path.read_text(encoding="utf-8"))
    r = requests.get(url, headers=_sec_headers(), timeout=timeout)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    data = r.json()
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(json.dumps(data), encoding="utf-8")
    return data


# ------------------------------------------------------------------ SEC EDGAR
def sec_cik_map(force=False):
    """ticker -> (cik, title) from the official SEC ticker file."""
    path = SEC_DIR / "company_tickers.json"
    raw = _get_json(SEC_TICKERS_URL, path, force=force)
    out = {}
    for row in (raw or {}).values():
        out[str(row.get("ticker", "")).upper()] = (int(row["cik_str"]), row.get("title") or "")
    return out


def _us_gaap(facts, tags, kind):
    """Annual series (end_date, value) from the tag in `tags` whose latest period is most recent.

    Companies migrate between XBRL tags over time, so the first tag with any data is not
    necessarily the current one; the tag with the newest reported period wins.
    """
    gaap = (facts or {}).get("facts", {}).get("us-gaap", {})
    candidates = []
    for tag in tags:
        units = gaap.get(tag, {}).get("units", {})
        rows = []
        for unit, items in units.items():
            if kind == "flow" and unit not in ("USD", "USD/shares"):
                continue
            for x in items:
                form = str(x.get("form", ""))
                if not (form.startswith("10-K") or form.startswith("20-F") or form.startswith("10-KT")):
                    continue
                if not x.get("end") or x.get("val") is None:
                    continue
                if kind == "flow":
                    if not x.get("start"):
                        continue
                    d0, d1 = dt.date.fromisoformat(x["start"]), dt.date.fromisoformat(x["end"])
                    if not (330 <= (d1 - d0).days <= 400):
                        continue
                    if x.get("fp") not in (None, "FY"):
                        continue
                rows.append((x["end"], float(x["val"]), x.get("filed", "")))
        if rows:
            best = {}
            for end, val, filed in rows:
                if end not in best or filed > best[end][1]:
                    best[end] = (val, filed)
            series = sorted((end, v[0]) for end, v in best.items())
            candidates.append(series)
    if not candidates:
        return []
    return max(candidates, key=lambda s: s[-1][0])


def _dei(facts, tag):
    dei = (facts or {}).get("facts", {}).get("dei", {})
    units = dei.get(tag, {}).get("units", {})
    rows = []
    for unit, items in units.items():
        for x in items:
            if x.get("end") and x.get("val") is not None:
                rows.append((x["end"], float(x["val"]), x.get("filed", "")))
    if not rows:
        return []
    best = {}
    for end, val, filed in rows:
        if end not in best or filed > best[end][1]:
            best[end] = (val, filed)
    return sorted((e, v[0]) for e, v in best.items())


def _latest(series, before=None):
    pts = [p for p in series if before is None or p[0] < before]
    return pts[-1] if pts else None


def _prev(series, end_date):
    y, m, d = map(int, end_date.split("-"))
    cutoff = dt.date(y - 1, m, d).isoformat()
    pts = [p for p in series if p[0] <= cutoff]
    return pts[-1] if pts else (series[0] if series and series[0][0] != end_date else None)


def parse_company_facts(facts, price=None):
    """Turn raw companyfacts into the normalised fundamental record."""
    rec = dict(name=None, sector="", industry="", roe=np.nan, profit_margin=np.nan, de=np.nan,
               payout=np.nan, rev_growth=np.nan, mktcap=np.nan, div_yield=np.nan, expense=np.nan,
               source="SEC EDGAR XBRL companyfacts", as_of=None)
    rev = _us_gaap(facts, REVENUE_TAGS, "flow")
    ni = _us_gaap(facts, NET_INCOME_TAGS, "flow")
    eq = _us_gaap(facts, EQUITY_TAGS, "instant")
    liab = _us_gaap(facts, LIAB_TAGS, "instant")
    assets = _us_gaap(facts, ASSET_TAGS, "instant")
    dps = _us_gaap(facts, DPS_TAGS, "flow")
    eps = _us_gaap(facts, EPS_TAGS, "flow")
    r = _latest(rev)
    if r:
        rec["as_of"] = r[0]
    if r and ni:
        n = _latest(ni, before=_next_day(r[0]))
        if n is not None:
            rec["profit_margin"] = n[1] / r[1] if r[1] > 0 else np.nan
            p = _prev(rev, r[0])
            if p is not None and p[1] > 0:
                rec["rev_growth"] = r[1] / p[1] - 1
    if eq:
        e = _latest(eq)
        if e and e[1] > 0:
            if ni:
                n = _latest(ni)
                # net income is a flow: align it to the equity date if possible
                if n is not None and n[0] <= e[0]:
                    rec["roe"] = n[1] / e[1]
            l = _latest(liab, before=_next_day(e[0])) if liab else None
            if l is None and assets:
                a = _latest(assets, before=_next_day(e[0]))
                if a is not None:
                    l = (a[0], a[1] - e[1])
            if l is not None:
                rec["de"] = l[1] / e[1]
            if dps and eps:
                dd = _latest(dps, before=_next_day(e[0]))
                ee = _latest(eps, before=_next_day(e[0]))
                if dd and ee and ee[1] > 0:
                    rec["payout"] = dd[1] / ee[1]
    if dps and price:
        d = _latest(dps)
        if d and price > 0:
            rec["div_yield"] = d[1] / price
    shares = _dei(facts, "EntityCommonStockSharesOutstanding")
    if not shares:
        shares = _us_gaap(facts, ["WeightedAverageNumberOfDilutedSharesOutstanding"], "flow")
    if shares and price:
        s = _latest(shares)
        if s:
            rec["mktcap"] = s[1] * price
    rec["name"] = (facts or {}).get("entityName")
    rec["industry"] = ""
    rec["sector"] = ""
    return rec


def _next_day(iso):
    return (dt.date.fromisoformat(iso) + dt.timedelta(days=1)).isoformat()


def _sec_one(ticker, cik, price, force, submissions):
    sub = submissions.get(ticker) or {}
    facts = _get_json(SEC_FACTS_URL.format(cik=cik), SEC_DIR / f"CIK{cik:010d}.json", force=force, timeout=60)
    if not facts:
        return ticker, None
    rec = parse_company_facts(facts, price)
    rec["industry"] = sub.get("sicDescription") or ""
    rec["sector"] = sic_sector(sub.get("sic"))
    rec["name"] = rec["name"] or sub.get("name") or ""
    rec["source"] = "SEC EDGAR XBRL companyfacts"
    rec["as_of"] = rec["as_of"] or dt.date.today().isoformat()
    return ticker, rec


# ------------------------------------------------------------------ Yahoo (yfinance)
def _yf_info(ticker):
    import yfinance as yf
    try:
        info = yf.Ticker(ticker).info or {}
    except Exception:
        return None
    if not info.get("shortName") and not info.get("longName"):
        return None
    return info


def yf_normalise(raw):
    """Raw Yahoo info dict -> normalised record (units handled by data._normalise)."""
    import data
    out = data._normalise(pd.DataFrame([raw])).iloc[0].to_dict()
    out["source"] = "Yahoo Finance (yfinance)"
    out["as_of"] = dt.date.today().isoformat()
    return out


# ------------------------------------------------------------------ cache + entry point
def _load_cache():
    if FUND_CACHE.exists():
        try:
            return json.loads(FUND_CACHE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"_records": {}, "_probe": {}}


def _save_cache(cache):
    C.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    FUND_CACHE.write_text(json.dumps(cache, default=lambda v: None if v != v else v), encoding="utf-8")


def _fresh_ts(rec, now):
    ts = rec.get("_ts", 0) if rec else 0
    return now - ts < C.INFO_TTL_DAYS * 86400


def _yahoo_available(cache, force, probe_ticker):
    """Yahoo quoteSummary needs a working cookie/crumb endpoint. Probe once per day."""
    p = cache.setdefault("_probe", {})
    now = time.time()
    if not force and p.get("ok") is not None and now - p.get("ts", 0) < 86400:
        return bool(p["ok"])
    info = _yf_info(probe_ticker) if probe_ticker else None
    p["ok"] = info is not None
    p["ts"] = now
    return bool(p["ok"])


def trailing_dividend_yield(ticker, price):
    """Trailing 12-month distributions / last price, from Yahoo price history events."""
    try:
        import yfinance as yf
        div = yf.Ticker(ticker).dividends
        if div is None or len(div) == 0 or not price:
            return np.nan
        cutoff = pd.Timestamp.now(tz=div.index.tz) - pd.Timedelta(days=365)
        total = float(div[div.index >= cutoff].sum())
        return total / price if total > 0 else np.nan
    except Exception:
        return np.nan


def fetch(tickers, universe=None, prices=None, force=False):
    """Return fundamentals DataFrame indexed by ticker (original schema + source/as_of).

    universe: DataFrame with ticker/kind/mission columns (for ETF names).
    prices: Series of last prices (for market cap and dividend yield).
    """
    cache = _load_cache()
    recs = cache.setdefault("_records", {})
    now = time.time()
    todo = [t for t in tickers if force or not _fresh_ts(recs.get(t), now)]
    if not todo:
        return _frame(tickers, recs)

    probe_ticker = next((t for t in tickers), None)
    use_yahoo = _yahoo_available(cache, force, probe_ticker)
    prices = prices if prices is not None else pd.Series(dtype=float)

    if use_yahoo:
        for i, t in enumerate(todo):
            info = _yf_info(t)
            if info:
                rec = yf_normalise(info)
                rec["_ts"] = now
                recs[t] = rec
            if i % 20 == 0:
                _save_cache(cache)
            time.sleep(C.INFO_SLEEP)
    else:
        ciks = sec_cik_map(force=False)
        try:
            subs_raw = json.loads((SEC_DIR / "submissions_index.json").read_text()) if (SEC_DIR / "submissions_index.json").exists() and not force else {}
        except Exception:
            subs_raw = {}
        stocks = [t for t in todo if t in ciks]
        missing = [t for t in todo if t not in ciks]

        def get_sub(t):
            cik = ciks[t][0]
            p = SEC_DIR / f"sub_{cik:010d}.json"
            try:
                d = _get_json(SEC_SUBMISSIONS_URL.format(cik=cik), p, force=force, timeout=30) or {}
                return t, {"sic": d.get("sic"), "sicDescription": d.get("sicDescription"),
                           "name": d.get("name")}
            except Exception:
                return t, {}

        subs = {}
        with ThreadPoolExecutor(max_workers=4) as ex:
            for t, d in ex.map(get_sub, stocks):
                subs[t] = d

        def work(t):
            cik = ciks[t][0]
            px = float(prices.get(t, np.nan)) if t in prices.index else np.nan
            try:
                return _sec_one(t, cik, None if np.isnan(px) else px, force, subs)
            except Exception:
                return t, None

        with ThreadPoolExecutor(max_workers=4) as ex:
            for t, rec in ex.map(work, stocks):
                if rec:
                    rec["_ts"] = now
                    recs[t] = rec
                else:
                    recs.setdefault(t, {})["_ts"] = now
                    recs[t].setdefault("source", "SEC EDGAR: no companyfacts")
        missing = missing + []
        for t in missing:
            recs.setdefault(t, {})["_ts"] = now
            recs[t].setdefault("source", "no SEC filer match")

    # ---- ETFs and anything without SEC facts: name from the configured universe,
    #      trailing distribution yield from Yahoo price-history events.
    uni = universe.set_index("ticker") if universe is not None and len(universe) else None
    need_div = []
    for t in tickers:
        r = recs.get(t) or {}
        if not r.get("name") and uni is not None and t in uni.index:
            r["name"] = str(uni.at[t, "mission"])
        if r.get("div_yield") is None or (isinstance(r.get("div_yield"), float) and np.isnan(r["div_yield"])):
            need_div.append(t)
    if need_div:
        def div_work(t):
            px = float(prices.get(t, np.nan)) if t in prices.index else np.nan
            return t, trailing_dividend_yield(t, None if np.isnan(px) else px)
        with ThreadPoolExecutor(max_workers=4) as ex:
            for t, y in ex.map(div_work, need_div):
                if not np.isnan(y):
                    recs.setdefault(t, {})["div_yield"] = float(y)
                    recs[t].setdefault("name", "")

    _save_cache(cache)
    return _frame(tickers, recs)


def _frame(tickers, recs):
    rows = []
    for t in tickers:
        r = dict(recs.get(t) or {})
        r.pop("_ts", None)
        r["ticker"] = t
        rows.append(r)
    df = pd.DataFrame(rows).set_index("ticker")
    for c in COLUMNS:
        if c not in df.columns:
            df[c] = np.nan
    for c in ("roe", "profit_margin", "de", "payout", "rev_growth", "mktcap", "div_yield", "expense"):
        df[c] = pd.to_numeric(df[c], errors="coerce").astype(float)
    return df[COLUMNS].reindex(tickers)
