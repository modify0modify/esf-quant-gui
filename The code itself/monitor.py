"""Daily monitor: re-price the book, check drift, beta band and volatility spikes.

Reads data/holdings.csv (columns: ticker,shares; add a row 'CASH,<dollars>'). If the file
has no holdings yet, the latest pipeline trade tickets (outputs/trade_tickets.csv) are
used as planned holdings and reported as such. Also callable from the API:
`monitor.run(force=True)` returns a JSON-ready dict.
"""
import datetime as dt
import numpy as np
import pandas as pd
import config as C
import data
import theory as T


def garch_forecast(ret):
    """One-day-ahead annualised volatility. GARCH(1,1)-t via `arch`; EWMA fallback."""
    r = ret.dropna() * 100
    try:
        from arch import arch_model
        res = arch_model(r, mean="Constant", vol="GARCH", p=1, q=1, dist="t").fit(disp="off", show_warning=False)
        var1 = float(res.forecast(horizon=1).variance.iloc[-1, 0])
        p = res.params
        return np.sqrt(var1 * C.TRADING_DAYS) / 100, "GARCH(1,1)", float(p.get("alpha[1]", np.nan) + p.get("beta[1]", np.nan))
    except Exception:
        lam = C.EWMA_LAMBDA
        v = float(r.var())
        for x in r.values:
            v = lam * v + (1 - lam) * x ** 2
        return np.sqrt(v * C.TRADING_DAYS) / 100, "EWMA(0.94)", np.nan


def _load_book():
    """Return (shares Series, cash, entry prices Series or None, source label)."""
    hp = C.DATA_DIR / "holdings.csv"
    if hp.exists():
        try:
            h = pd.read_csv(hp)
            if len(h) and {"ticker", "shares"}.issubset(h.columns):
                h = h.dropna(subset=["ticker"])
                h["ticker"] = h["ticker"].astype(str).str.upper().str.strip()
                cash = float(pd.to_numeric(h.loc[h.ticker == "CASH", "shares"], errors="coerce").sum())
                h = h[h.ticker != "CASH"]
                shares = pd.to_numeric(h.set_index("ticker")["shares"], errors="coerce").dropna()
                shares = shares[shares > 0]
                if len(shares):
                    return shares, cash, None, "data/holdings.csv"
        except Exception:
            pass
    tp = C.OUT_DIR / "trade_tickets.csv"
    if tp.exists():
        try:
            t = pd.read_csv(tp).set_index("ticker")
            shares = pd.to_numeric(t["shares"], errors="coerce").dropna()
            shares = shares[shares > 0]
            if len(shares):
                cash = C.CAPITAL - float(pd.to_numeric(t["est_cost"], errors="coerce").fillna(0).sum())
                entry = pd.to_numeric(t["ref_price"], errors="coerce")
                return shares, cash, entry, "outputs/trade_tickets.csv (planned holdings)"
        except Exception:
            pass
    return None, None, None, None


def run(force=True):
    """Compute the monitor snapshot. Returns a dict or raises RuntimeError."""
    shares, cash, entry, source = _load_book()
    if shares is None:
        raise RuntimeError("No holdings to monitor: data/holdings.csv is empty and no pipeline trade tickets "
                           "exist in outputs/. Run the pipeline first or add holdings to data/holdings.csv.")
    sel_path = C.OUT_DIR / "selection.csv"
    sel = pd.read_csv(sel_path).set_index("ticker") if sel_path.exists() and sel_path.stat().st_size > 0 else None
    tickers = list(shares.index)
    close, _ = data.download_prices(tickers + ["SPY"], force=force, cache_name="prices_monitor")
    close = close.ffill(limit=5)
    missing = [t for t in tickers if t not in close.columns or close[t].dropna().empty]
    if missing:
        raise RuntimeError(f"No price data available for holdings: {', '.join(missing)}")
    px = close.iloc[-1]
    as_of = pd.Timestamp(close.index[-1]).date().isoformat()
    mv = shares * px[tickers]
    total = float(mv.sum() + cash)
    uni = data.build_universe().set_index("ticker")
    sleeve = (sel["sleeve"].reindex(mv.index) if sel is not None else pd.Series(index=mv.index, dtype=object))
    sleeve = sleeve.fillna(pd.Series(uni["sleeve"].reindex(mv.index)))
    kind = (sel["kind"].reindex(mv.index) if sel is not None else pd.Series(index=mv.index, dtype=object))
    kind = kind.fillna(pd.Series(uni["kind"].reindex(mv.index)))
    sw = mv.groupby(sleeve).sum() / total
    rets = close.pct_change().dropna(how="all")
    rb = rets["SPY"].tail(252)
    beta = rets[tickers].tail(252).apply(lambda s: s.cov(rb)) / rb.var()
    pbeta = float((mv / total * beta).sum())

    alerts = []
    for s, tgt in C.SLEEVE_TARGET.items():
        d = float(sw.get(s, 0.0)) - tgt
        if abs(d) > C.DRIFT_BAND:
            alerts.append({"level": "warn", "text": f"Sleeve {s} drift {d:+.1%} against a {tgt:.0%} target — rebalance review."})
        else:
            alerts.append({"level": "info", "text": f"{s.title()} sleeve at {sw.get(s, 0.0):.1%} against a {tgt:.0%} target; inside the ±{C.DRIFT_BAND:.0%} drift band."})
    if C.BETA_LO <= pbeta <= C.BETA_HI:
        alerts.append({"level": "info", "text": f"Portfolio beta {pbeta:.2f} inside the {C.BETA_LO:.2f}–{C.BETA_HI:.2f} mandate band."})
    else:
        alerts.append({"level": "warn", "text": f"Portfolio beta {pbeta:.2f} is outside the {C.BETA_LO:.2f}–{C.BETA_HI:.2f} mandate band."})

    rows = []
    prev = close.iloc[-2] if len(close) > 1 else px
    for t in tickers:
        fc, model, pers = garch_forecast(rets[t])
        real = float(rets[t].tail(252).std() * np.sqrt(C.TRADING_DAYS))
        ratio = fc / real if real > 0 else np.nan
        below = bool(px[t] < close[t].tail(C.SMA_DAYS).mean())
        spike = bool(np.isfinite(ratio) and ratio > C.GARCH_SPIKE)
        status = "TRIM" if (spike and below) else ("WATCH" if spike else "OK")
        ref = float(entry.get(t, np.nan)) if entry is not None else float(prev.get(t, px[t]))
        if not np.isfinite(ref) or ref <= 0:
            ref = float(px[t])
        if status == "TRIM":
            alerts.append({"level": "warn", "text": f"{t} volatility forecast {ratio:.2f}x its realised level and price below the {C.SMA_DAYS}-day average — trim candidate."})
        rows.append(dict(ticker=t, sleeve=str(sleeve[t]), kind=str(kind[t]), shares=int(shares[t]),
                         price=round(float(px[t]), 2), value=round(float(mv[t]), 2), beta=round(float(beta[t]), 3),
                         forecastVol=round(float(fc), 4), realisedVol=round(real, 4),
                         spikeRatio=round(float(ratio), 2) if np.isfinite(ratio) else None,
                         below200d=below, status=status, pnl=round(float(px[t]) / ref - 1, 4),
                         weight=round(float(mv[t]) / total, 4), model=model,
                         persistence=None if not np.isfinite(pers) else round(pers, 3),
                         asOf=as_of))

    w = (mv / mv.sum())
    pr = (rets[tickers].tail(252) * w).sum(axis=1)
    pf, pm, _ppers = garch_forecast(pr)
    real_p = float(pr.std() * np.sqrt(C.TRADING_DAYS))

    return dict(
        asOf=as_of, retrievedAt=dt.datetime.now().isoformat(timespec="seconds"), source=source,
        value=round(float(mv.sum()), 2), cash=round(float(cash), 2),
        pnl=round(total / C.CAPITAL - 1, 4), beta=round(pbeta, 3),
        forecastVol=round(float(pf), 4), realisedVol=round(real_p, 4), model=pm,
        holdings=rows,
        sleeveActual={str(k): round(float(v), 4) for k, v in sw.items()},
        alerts=alerts,
        priceSource="Yahoo Finance via yfinance (daily adjusted close, delayed end-of-day)",
    )


def main():
    try:
        out = run(force=True)
    except RuntimeError as e:
        print(str(e))
        return
    print(f"\nMONITOR {out['asOf']}   value ${out['value']:,.0f}  (P&L {out['pnl']:+.2%} vs ${C.CAPITAL:,.0f})  cash ${out['cash']:,.0f}")
    print(f"Source: {out['source']}")
    print(f"Portfolio beta {out['beta']:.2f}  (band {C.BETA_LO}-{C.BETA_HI})")
    for s, tgt in C.SLEEVE_TARGET.items():
        print(f"  {s:10s} {out['sleeveActual'].get(s, 0.0):6.1%} (target {tgt:.0%})")
    df = pd.DataFrame(out["holdings"]).set_index("ticker")
    print("\nPer holding:")
    print(df[["sleeve", "weight", "beta", "forecastVol", "realisedVol", "spikeRatio", "below200d", "model", "status"]].to_string())
    print(f"\nPortfolio {out['model']} one-day-ahead vol {out['forecastVol']:.1%} annualised "
          f"(1y realised {out['realisedVol']:.1%})")
    print("\nALERTS:" if out["alerts"] else "\nNo alerts.")
    for a in out["alerts"]:
        print("  -", a["text"])
    C.OUT_DIR.mkdir(exist_ok=True)
    df.to_csv(C.OUT_DIR / f"monitor_{dt.date.today()}.csv")


if __name__ == "__main__":
    main()
