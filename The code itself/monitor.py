"""Daily monitor.  python monitor.py
Reads data/holdings.csv (columns: ticker,shares; add a row 'CASH,<dollars>') and outputs/selection.csv."""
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


def main():
    hp = C.DATA_DIR / "holdings.csv"
    sp = C.OUT_DIR / "selection.csv"
    if not hp.exists() or not sp.exists():
        print("Need data/holdings.csv (ticker,shares) and outputs/selection.csv (run run_all.py first).")
        return
    h = pd.read_csv(hp)
    h["ticker"] = h["ticker"].astype(str).str.upper().str.strip()
    cash = float(h.loc[h.ticker == "CASH", "shares"].sum())
    h = h[h.ticker != "CASH"].set_index("ticker")
    sel = pd.read_csv(sp).set_index("ticker")
    close, _ = data.download_prices(list(h.index) + ["SPY"], force=True, cache_name="prices_monitor")
    close = close.ffill(limit=5)
    px = close.iloc[-1]
    mv = h["shares"] * px[h.index]
    total = float(mv.sum() + cash)
    sleeve = sel["sleeve"].reindex(mv.index)
    sw = mv.groupby(sleeve).sum() / total
    rets = close.pct_change().dropna(how="all")
    rb = rets["SPY"].tail(252)
    beta = rets[h.index].tail(252).apply(lambda s: s.cov(rb)) / rb.var()
    pbeta = float((mv / total * beta).sum())

    print(f"\nMONITOR {dt.date.today()}   value ${total:,.0f}  (P&L {total / C.CAPITAL - 1:+.2%} vs ${C.CAPITAL:,.0f})  cash ${cash:,.0f}")
    print(f"Portfolio beta {pbeta:.2f}  (band {C.BETA_LO}-{C.BETA_HI})", "" if C.BETA_LO <= pbeta <= C.BETA_HI else "  <-- OUTSIDE BAND")
    print("\nSleeve drift:")
    alerts = []
    for s, tgt in C.SLEEVE_TARGET.items():
        d = float(sw.get(s, 0.0)) - tgt
        flag = "  <-- REBALANCE" if abs(d) > C.DRIFT_BAND else ""
        print(f"  {s:10s} {sw.get(s, 0.0):6.1%} (target {tgt:.0%}, drift {d:+.1%}){flag}")
        if flag:
            alerts.append(f"Sleeve {s} drift {d:+.1%}")

    rows = []
    for t in h.index:
        fc, model, pers = garch_forecast(rets[t])
        real = float(rets[t].tail(252).std() * np.sqrt(C.TRADING_DAYS))
        ratio = fc / real if real > 0 else np.nan
        below = bool(px[t] < close[t].tail(C.SMA_DAYS).mean())
        spike = bool(ratio > C.GARCH_SPIKE)
        status = "TRIM CANDIDATE" if (spike and below) else ("watch: vol spike" if spike else "ok")
        if status == "TRIM CANDIDATE":
            alerts.append(f"{t}: vol spike {ratio:.1f}x AND below 200d average")
        rows.append(dict(ticker=t, sleeve=sleeve[t], weight=mv[t] / total, beta=beta[t], fc_vol=fc,
                         realised_vol=real, spike_ratio=ratio, below_200d=below, model=model, persistence=pers, status=status))
    out = pd.DataFrame(rows).set_index("ticker")
    print("\nPer holding:")
    print(out.to_string(float_format=lambda x: f"{x:.3f}"))
    pr = (rets[h.index].tail(252) * (mv / mv.sum())).sum(axis=1)
    pf, pm, _ = garch_forecast(pr)
    print(f"\nPortfolio {pm} one-day-ahead vol {pf:.1%} annualised (1y realised {pr.std() * np.sqrt(252):.1%})")
    print("\nALERTS:" if alerts else "\nNo alerts.")
    for a in alerts:
        print("  -", a)
    C.OUT_DIR.mkdir(exist_ok=True)
    out.to_csv(C.OUT_DIR / f"monitor_{dt.date.today()}.csv")


if __name__ == "__main__":
    main()