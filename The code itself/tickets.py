"""Share rounding, trade tickets, selection cards, Excel workbook."""
import datetime as dt
import numpy as np
import pandas as pd
import config as C


def round_to_shares(w, prices):
    prices = prices.reindex(w.index)
    shares = np.floor(w * C.CAPITAL / prices).astype(int)
    cash = C.CAPITAL - float((shares * prices).sum())
    while True:
        gap = (w - shares * prices / C.CAPITAL).sort_values(ascending=False)
        bought = False
        for t in gap.index:
            if gap[t] < -0.005:
                break
            if prices[t] <= cash:
                shares[t] += 1
                cash -= float(prices[t])
                bought = True
                break
        if not bought:
            break
    return shares


def realised(shares, prices, meta, beta):
    val = shares * prices.reindex(shares.index)
    rw = val / C.CAPITAL
    sleeve = rw.groupby(meta.loc[rw.index, "sleeve"]).sum()
    return dict(weights=rw, sleeve=sleeve, cash=C.CAPITAL - float(val.sum()),
                beta=float((rw * beta.loc[rw.index]).sum()))


def next_earnings(t):
    try:
        import yfinance as yf
        cal = yf.Ticker(t).calendar
        dates = cal.get("Earnings Date") if isinstance(cal, dict) else None
        if not dates:
            return None
        today = dt.date.today()
        fut = sorted(d for d in dates if d >= today)
        return fut[0] if fut else None
    except Exception:
        return None


def build_ticket_table(w, shares, prices, pool, beta, loo, beaten, earn):
    start, end = dt.date.fromisoformat(C.START_DATE), dt.date.fromisoformat(C.END_DATE)
    rows = []
    for t in w.sort_values(ascending=False).index:
        p = pool.loc[t]
        px = float(prices[t])
        e = earn.get(t)
        checks = []
        if p["kind"] == "etf" and t not in C.PLATFORM_CONFIRMED:
            checks.append("VERIFY TICKER EXISTS IN SIMULATOR")
        if e is not None and start <= e <= end:
            checks.append(f"EARNINGS {e} INSIDE WINDOW")
        lo = loo.loc[t] if t in loo.index else None
        contrib = ("" if lo is None or np.isnan(lo["g_contrib"])
                   else f" It adds {lo['g_contrib']:+.2%} to portfolio g and {lo['vol_contrib']:+.2%} to volatility.")
        beat = f" Kept over {', '.join(beaten[t])} (corr above threshold)." if t in beaten else ""
        rows.append(dict(
            ticker=t, side="BUY", shares=int(shares[t]), ref_price=round(px, 2),
            limit_price=round(px * 1.005, 2), est_cost=round(int(shares[t]) * px, 2),
            target_w=round(float(w[t]), 4), actual_w=round(int(shares[t]) * px / C.CAPITAL, 4),
            sleeve=p["sleeve"], kind=p["kind"], mission=p["mission"], score=round(float(p["score"]), 2),
            rank=f"{int(p['rank_in_group'])}/{int(p['group_size'])}", beta=round(float(beta[t]), 2),
            ann_vol=round(float(p["ann_vol"]), 3), stability=round(float(p["stability"]), 2),
            next_earnings=str(e) if e else "", checks="; ".join(checks),
            rationale=(f"{p['sleeve'].title()} sleeve ({p['mission']}). Ranked {int(p['rank_in_group'])} of "
                       f"{int(p['group_size'])} {p['kind']}s on sleeve score ({p['score']:+.2f}); passed every gate. "
                       f"Beta {beta[t]:.2f}, vol {p['ann_vol']:.0%}. Shortlist stability {p['stability']:.0%} "
                       f"under +/-20% score-weight noise.{contrib}{beat}")))
    return pd.DataFrame(rows)


def write_cards(table, pool, path):
    lines = ["# Selection cards\n"]
    for _, r in table.iterrows():
        p = pool.loc[r["ticker"]]
        lines += [f"## {r['ticker']}: {r['sleeve']} / {r['mission']}",
                  f"- **Weight:** target {r['target_w']:.1%}, actual {r['actual_w']:.1%} ({r['shares']} shares)",
                  f"- **Gates passed:** {p['gate_summary']}",
                  f"- **Score / rank:** {r['score']:+.2f}, rank {r['rank']} in its group",
                  f"- **Stability:** {r['stability']:.0%} of 200 perturbed rankings",
                  f"- **Beta / vol:** {r['beta']} / {r['ann_vol']:.1%}",
                  f"- **Next earnings:** {r['next_earnings'] or 'unknown'}",
                  f"- **Checks:** {r['checks'] or 'none'}",
                  f"- **Rationale:** {r['rationale']}\n"]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_excel(path, sheets):
    try:
        with pd.ExcelWriter(path, engine="openpyxl") as xw:
            for name, df in sheets.items():
                df.to_excel(xw, sheet_name=name[:31], index=not isinstance(df.index, pd.RangeIndex))
        return True
    except Exception as e:
        print(f"  Excel export failed ({e}); CSVs were still written.")
        return False