"""Universe, price download and fundamentals, all cached to disk."""
import io, json, time
import numpy as np
import pandas as pd
import config as C

INFO_FIELDS = ["shortName", "sector", "industry", "returnOnEquity", "profitMargins", "debtToEquity",
               "dividendRate", "dividendYield", "trailingAnnualDividendYield", "yield", "payoutRatio",
               "revenueGrowth", "marketCap", "currentPrice", "previousClose",
               "netExpenseRatio", "annualReportExpenseRatio"]


def _norm(t):
    return str(t).strip().upper().replace(".", "-")


def _fresh(path, hours):
    return path.exists() and (time.time() - path.stat().st_mtime) / 3600 < hours


# ---------------------------------------------------------------- universe
def load_holdings_csvs():
    """Count how many user-supplied ETF holdings CSVs contain each ticker (ESG evidence)."""
    counts = {}
    if not C.HOLDINGS_CSV_DIR.exists():
        return pd.Series(dtype=int)
    for p in sorted(C.HOLDINGS_CSV_DIR.glob("*.csv")):
        try:
            lines = p.read_text(encoding="utf-8-sig", errors="ignore").splitlines()
            start = next(i for i, l in enumerate(lines)
                         if l.split(",")[0].strip().strip('"').lower() in ("ticker", "symbol"))
            df = pd.read_csv(io.StringIO("\n".join(lines[start:])), on_bad_lines="skip")
            col = next(c for c in df.columns if c.strip().lower() in ("ticker", "symbol"))
            if "Asset Class" in df.columns:
                df = df[df["Asset Class"].astype(str).str.lower().eq("equity")]
            syms = df[col].dropna().astype(str).map(_norm)
            syms = syms[syms.str.fullmatch(r"[A-Z]{1,5}(-[A-Z])?")]
            for s in set(syms):
                counts[s] = counts.get(s, 0) + 1
        except Exception as e:
            print(f"  could not parse {p.name}: {e}")
    return pd.Series(counts, dtype=int)


def build_universe():
    rows = []

    def add(t, kind, sleeve, mission, evid, mfit, curated=True):
        rows.append(dict(ticker=_norm(t), kind=kind, sleeve=sleeve, mission=mission,
                         esg_evidence=evid, mission_fit=mfit, curated=curated))

    for t, (d, m) in C.DEFENSIVE_ETFS.items():
        add(t, "etf", "defensive", d, 1, m)
    for t, d in C.CORE_ETFS.items():
        add(t, "etf", "core", d, 1, 0)
    for t, (d, tag) in C.THEMATIC_ETFS.items():
        add(t, "etf", "thematic", f"{tag}: {d}", 1, 1)
    for t, tag in C.THEMATIC_STOCKS.items():
        add(t, "stock", "thematic", tag, 1, 1)
    counts = load_holdings_csvs()
    for t in C.CORE_STOCKS:
        add(t, "stock", "core", "ESG-eligible quality dividend payer", 1 + int(counts.get(_norm(t), 0)), 0)
    for t, c in counts.items():
        add(t, "stock", "core", "ESG ETF constituent (holdings CSV)", int(c), 0, False)
    add("SPY", "etf", "benchmark", "benchmark", 0, 0)

    df = pd.DataFrame(rows).drop_duplicates("ticker", keep="first")
    df = df[~df.ticker.isin(C.BLOCKED - {"SPY"})]
    if C.STRICT_PLATFORM:
        df = df[(df.kind == "stock") | df.ticker.isin(C.PLATFORM_CONFIRMED) | (df.sleeve == "benchmark")]
    df["confirmed"] = df.ticker.isin(C.PLATFORM_CONFIRMED) | (df.kind == "stock")
    return df.reset_index(drop=True)


# ---------------------------------------------------------------- prices
def download_prices(tickers, force=False, cache_name="prices"):
    import yfinance as yf
    C.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    tickers = sorted(set(tickers))
    path = C.CACHE_DIR / f"{cache_name}.pkl"
    if not force and _fresh(path, C.CACHE_HOURS):
        close, vol = pd.read_pickle(path)
        if set(tickers) <= set(close.columns):
            return close[tickers], vol[tickers]
    closes, vols = [], []
    for i in range(0, len(tickers), 80):
        chunk = tickers[i:i + 80]
        print(f"  downloading prices {i + 1}-{i + len(chunk)} of {len(tickers)}")
        df = yf.download(chunk, period=C.PRICE_HISTORY, auto_adjust=True, progress=False, threads=True)
        if df is None or df.empty:
            continue
        if isinstance(df.columns, pd.MultiIndex):
            c, v = df["Close"], df["Volume"]
        else:
            c = df[["Close"]].rename(columns={"Close": chunk[0]})
            v = df[["Volume"]].rename(columns={"Volume": chunk[0]})
        closes.append(c)
        vols.append(v)
    if not closes:
        raise RuntimeError("No price data downloaded. Check your internet connection.")
    close = pd.concat(closes, axis=1)
    vol = pd.concat(vols, axis=1)
    close = close.loc[:, ~close.columns.duplicated()].dropna(axis=1, how="all").sort_index()
    vol = vol.loc[:, ~vol.columns.duplicated()].reindex(columns=close.columns).sort_index()
    missing = sorted(set(tickers) - set(close.columns))
    if missing:
        print(f"  no data for: {missing}")
    pd.to_pickle((close, vol), path)
    return close.reindex(columns=[t for t in tickers if t in close.columns]), \
        vol.reindex(columns=[t for t in tickers if t in close.columns])


# ---------------------------------------------------------------- fundamentals
def fetch_info(tickers, force=False):
    import yfinance as yf
    C.CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = C.CACHE_DIR / "info.json"
    cache = json.loads(path.read_text()) if path.exists() else {}
    now = time.time()
    todo = [t for t in tickers
            if force or t not in cache or now - cache[t].get("_ts", 0) > C.INFO_TTL_DAYS * 86400]
    for i, t in enumerate(todo):
        try:
            info = yf.Ticker(t).info or {}
        except Exception:
            info = {}
        if info:
            rec = {k: info.get(k) for k in INFO_FIELDS}
            rec["_ts"] = now
            cache[t] = rec
        if i % 20 == 0:
            print(f"  fundamentals {i}/{len(todo)}")
            path.write_text(json.dumps(cache))
        time.sleep(C.INFO_SLEEP)
    path.write_text(json.dumps(cache))
    raw = pd.DataFrame({t: cache[t] for t in tickers if t in cache}).T
    return _normalise(raw.reindex(tickers))


def _normalise(raw):
    raw = raw.reindex(columns=INFO_FIELDS)

    def num(c):
        return pd.to_numeric(raw[c], errors="coerce")

    out = pd.DataFrame(index=raw.index)
    out["name"] = raw["shortName"]
    out["sector"] = raw["sector"]
    out["industry"] = raw["industry"]
    out["roe"] = num("returnOnEquity")
    out["profit_margin"] = num("profitMargins")
    out["de"] = num("debtToEquity") / 100.0          # yfinance reports percent
    out["payout"] = num("payoutRatio")
    out["rev_growth"] = num("revenueGrowth")
    out["mktcap"] = num("marketCap")
    price = num("currentPrice").fillna(num("previousClose"))
    y = (num("dividendRate") / price).fillna(num("yield")).fillna(num("trailingAnnualDividendYield"))
    out["div_yield"] = y.where(y < 0.15)             # >15% treated as a unit error -> NaN
    exp = num("annualReportExpenseRatio").fillna(num("netExpenseRatio") / 100.0)
    out["expense"] = exp.where(exp < 0.05)
    return out