"""One command:  python run_all.py   (add --refresh to force fresh data, --no-charts to skip PNGs)"""
import argparse, sys
import numpy as np
import pandas as pd
import config as C
import data, screen, estimate, optimize, risk, tickets, plots
import theory as T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--no-charts", action="store_true")
    args = ap.parse_args()
    C.OUT_DIR.mkdir(parents=True, exist_ok=True)

    print("[1/7] Universe and prices")
    uni = data.build_universe()
    print(f"  {len(uni)} candidates")
    close, volume = data.download_prices(list(uni.ticker), force=args.refresh)

    print("[2/7] Screen")
    sc = screen.run_screen(uni, close, volume, refresh=args.refresh)
    pool, shortlist = sc["pool"], sc["shortlist"]
    sc["gate_report"].to_csv(C.OUT_DIR / "gate_report.csv")
    print(f"  {len(pool)} passed the gates; {len(shortlist)} shortlisted")
    counts = pool.loc[shortlist].groupby("sleeve").size()
    for s in C.SLEEVE_TARGET:
        if counts.get(s, 0) == 0:
            sys.exit(f"No shortlisted names for sleeve '{s}'. See outputs/gate_report.csv for why names failed.")

    print("[3/7] Estimate mu, Sigma, beta")
    names = shortlist + ["SPY"]
    rets = estimate.asset_returns(close, names)
    Sigma, delta = estimate.shrunk_cov(rets)
    beta = estimate.betas(rets)
    meta = pool.loc[shortlist, ["sleeve", "kind"]].copy()
    sleeve_all = meta["sleeve"].reindex(names).fillna("benchmark")
    mu = estimate.expected_returns(rets, beta, sc["stats"], sleeve_all)
    print(f"  Ledoit-Wolf shrinkage intensity {delta:.3f}; {len(rets)} daily observations")

    print("[4/7] Optimise")
    res = {o: optimize.optimize_portfolio(o, mu, Sigma, meta, beta) for o in ("max_g", "min_var", "max_sharpe")}
    if res["max_g"] is None:
        sys.exit("Optimiser found no feasible portfolio. Likely the beta band is unreachable with this shortlist. "
                 "Check betas in outputs/shortlist.csv or widen C.BETA_LO/BETA_HI.")
    w = res["max_g"]["weights"].sort_values(ascending=False)
    for n in res["max_g"]["notes"]:
        print("  note:", n)
    pd.concat({"mu": mu, "beta": beta}, axis=1).to_csv(C.OUT_DIR / "mu_beta.csv")
    pool.loc[shortlist].to_csv(C.OUT_DIR / "shortlist.csv")

    print("[5/7] Trade tickets")
    prices = sc["stats"]["last_price"]
    shares = tickets.round_to_shares(w, prices)
    real = tickets.realised(shares, prices, meta, beta)
    loo = optimize.leave_one_out(w, mu, Sigma, beta, meta)
    earn = {t: tickets.next_earnings(t) for t in w.index if meta.at[t, "kind"] == "stock"}
    table = tickets.build_ticket_table(w, shares, prices, pool, beta, loo, sc["beaten"], earn)
    table.to_csv(C.OUT_DIR / "trade_tickets.csv", index=False)
    table.assign(date=C.START_DATE, status="PLANNED")[
        ["date", "ticker", "side", "shares", "limit_price", "sleeve", "rationale", "status"]
    ].to_csv(C.OUT_DIR / "trade_log.csv", index=False)
    table[["ticker", "sleeve", "kind", "shares"]].to_csv(C.OUT_DIR / "selection.csv", index=False)
    table[["ticker", "shares"]].assign(note="EDIT to actual fills and copy to data/holdings.csv").to_csv(
        C.OUT_DIR / "holdings_template.csv", index=False)
    tickets.write_cards(table, pool, C.OUT_DIR / "selection_cards.md")

    print("[6/7] Risk report")
    def full(x):
        return x.reindex(names).fillna(0.0)
    port = {"CHOSEN (max growth g)": full(w)}
    if res["min_var"]:
        port["Min variance"] = full(res["min_var"]["weights"])
    if res["max_sharpe"]:
        port["Max Sharpe"] = full(res["max_sharpe"]["weights"])
    port["Equal weight (same names)"] = full(pd.Series(1 / len(w), index=w.index))
    port["SPY 100%"] = full(pd.Series({"SPY": 1.0}))
    dnames = [t for t in w.index if meta.at[t, "sleeve"] == "defensive"]
    naive = pd.Series({"SPY": 0.6}).append(pd.Series(0.4 / len(dnames), index=dnames)) \
        if hasattr(pd.Series, "append") else pd.concat([pd.Series({"SPY": 0.6}), pd.Series(0.4 / len(dnames), index=dnames)])
    port["Naive 60% SPY / 40% defensive"] = full(naive)
    comp, evals = risk.compare(port, mu, Sigma, beta, rets)
    comp.to_csv(C.OUT_DIR / "comparison.csv")
    ev = evals["CHOSEN (max growth g)"]
    st = ev["_stats"]
    ruin = risk.ruin_table(st["g"], st["var"], ev["_paths"])
    port_rets = (rets[w.index] * w).sum(axis=1)
    hist = risk.hist_risk(port_rets)
    ruin.to_csv(C.OUT_DIR / "ruin_table.csv", index=False)
    pd.Series(hist).to_csv(C.OUT_DIR / "historical_risk.csv")
    pd.DataFrame(T.REGISTRY, columns=["formula", "source", "where_in_code", "role"]).to_csv(
        C.OUT_DIR / "theory_registry.csv", index=False)
    fr = optimize.frontier(mu, Sigma, meta, beta)

    if not args.no_charts:
        try:
            pts = {k: (v["vol"], v["mu"]) for k, v in comp.iterrows() if k in
                   ("CHOSEN (max growth g)", "Min variance", "Max Sharpe", "SPY 100%", "Equal weight (same names)")}
            plots.frontier(fr, pts, C.OUT_DIR / "frontier.png")
            plots.mc_hist(ev["_end"], ev["VaR95_$"], ev["CVaR95_$"], C.OUT_DIR / "mc_distribution.png")
            plots.ruin(ruin, C.OUT_DIR / "ruin.png")
            plots.logit(C.OUT_DIR / "logit_illustration.png")
        except Exception as e:
            print("  charts skipped:", e)

    print("[7/7] Excel workbook")
    tickets.write_excel(C.OUT_DIR / "portfolio_workbook.xlsx", {
        "Trades": table, "Comparison": comp, "Ruin": ruin, "HistRisk": pd.Series(hist, name="value").to_frame(),
        "Frontier": fr, "Shortlist": pool.loc[shortlist].drop(columns=["gate_summary"]),
        "GateReport": sc["gate_report"], "Theory": pd.DataFrame(T.REGISTRY, columns=["formula", "source", "where", "role"])})

    # ------------------------------------------------ console summary
    print("\n" + "=" * 78)
    print("PROPOSED PORTFOLIO")
    print(table[["ticker", "sleeve", "shares", "limit_price", "target_w", "actual_w", "beta", "checks"]].to_string(index=False))
    print(f"\nHoldings {len(w)} | cash left ${real['cash']:,.0f} | realised beta {real['beta']:.2f} "
          f"(band {C.BETA_LO}-{C.BETA_HI})")
    for s, tgt in C.SLEEVE_TARGET.items():
        d = real["sleeve"].get(s, 0) - tgt
        print(f"  {s:10s} {real['sleeve'].get(s, 0):6.1%} vs {tgt:.0%}  "
              + ("OK" if abs(d) <= C.DRIFT_BAND else "OUTSIDE +/-3% BAND"))
    print(f"\nAnnual mu {st['mu']:.2%}  vol {st['vol']:.2%}  g {st['g']:.2%}  Sharpe {st['sharpe']:.2f}")
    print(f"{C.HORIZON_DAYS}-day simulated (Student-t, nu={C.T_DOF}): VaR95 ${ev['VaR95_$']:,.0f}, "
          f"CVaR95 ${ev['CVaR95_$']:,.0f}, P(end < $100k) {ev['P(end<100k)']:.1%}")
    print("\nComparison:")
    print(comp[["mu", "vol", "g", "beta", "CVaR95_$", "P(end<100k)", "PT_certainty_equiv_%"]].to_string(
        float_format=lambda x: f"{x:,.3f}"))
    print("\nRuin / floor-breach probabilities:")
    print(ruin.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    todo = table[table.checks != ""][["ticker", "checks"]]
    if len(todo):
        print("\nDO THESE BEFORE TRADING:")
        print(todo.to_string(index=False))
    print(f"\nFiles are in {C.OUT_DIR}")


if __name__ == "__main__":
    main()