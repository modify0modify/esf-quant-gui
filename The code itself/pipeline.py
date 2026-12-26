"""Seven-stage pipeline orchestration, shared by the CLI (run_all.py) and the API server.

The quantitative work lives in the original modules (data, screen, estimate, optimize,
risk, tickets, plots, theory). This module only sequences them, writes the outputs/
artefacts and returns everything in memory so the server can serve it.
"""
import time
import numpy as np
import pandas as pd
import config as C
import data, screen, estimate, optimize, risk, tickets, plots
import theory as T

STAGE_DEFS = [
    ("data", "Universe & prices"),
    ("screen", "Hard gates"),
    ("select", "Score & de-duplicate"),
    ("estimate", "Estimate μ, Σ, β"),
    ("optimize", "Optimise portfolio"),
    ("tickets", "Trade tickets"),
    ("risk", "Risk & ruin"),
]


def _noop(*_a, **_k):
    pass


OUT_STAGE = {
    "gate_report.csv": "Screen", "shortlist.csv": "Selection", "mu_beta.csv": "Estimates",
    "trade_tickets.csv": "Order list", "trade_log.csv": "Order list", "selection.csv": "Order list",
    "holdings_template.csv": "Order list", "selection_cards.md": "Order list",
    "comparison.csv": "Risk", "ruin_table.csv": "Risk", "historical_risk.csv": "Risk",
    "theory_registry.csv": "Risk", "frontier.png": "Risk", "mc_distribution.png": "Risk",
    "ruin.png": "Risk", "logit_illustration.png": "Illustration", "portfolio_workbook.xlsx": "Bundle",
}


def _outputs():
    rows = []
    if not C.OUT_DIR.exists():
        return rows
    for p in sorted(C.OUT_DIR.iterdir()):
        if p.name.startswith(".") or p.name in ("api_snapshot.json",) or p.name.startswith("monitor_"):
            continue
        if p.suffix == ".csv":
            try:
                df = pd.read_csv(p, nrows=5)
                n = sum(1 for _ in open(p, encoding="utf-8-sig")) - 1
                shape = f"{max(n, 0)} rows · {len(df.columns)} cols"
            except Exception:
                shape = "csv"
        elif p.suffix == ".xlsx":
            try:
                shape = f"{len(pd.ExcelFile(p).sheet_names)} sheets"
            except Exception:
                shape = "workbook"
        elif p.suffix == ".md":
            shape = "markdown"
        elif p.suffix == ".png":
            shape = "chart"
        else:
            shape = p.suffix.lstrip(".")
        rows.append({"file": p.name, "shape": shape, "stage": OUT_STAGE.get(p.name, "Output")})
    return rows


def _preflight(res):
    sc, close, shortlist, pool = res["sc"], res["close"], res["shortlist"], res["pool"]
    gr = res["gate_report"]
    sl_sum = sum(C.SLEEVE_TARGET.values())
    stk_src = gr.loc[gr["kind"] == "stock", "source"].dropna() if "source" in gr.columns else pd.Series(dtype=object)
    stk_src = stk_src[~stk_src.str.startswith("no ")]
    fetched = int((gr["kind"] == "stock").sum())
    with_src = int(gr.loc[gr["kind"] == "stock", "source"].notna().sum()) if "source" in gr.columns else 0
    bets = pool.loc[shortlist, "beta"].dropna()
    lo, hi = float(bets.min()) if len(bets) else np.nan, float(bets.max()) if len(bets) else np.nan
    reach = bool(len(bets) and hi >= C.BETA_LO and lo <= C.BETA_HI)
    held = list(res["w"].index)
    return [
        {"label": "Sleeve targets sum to 1.00", "ok": abs(sl_sum - 1) < 1e-9,
         "detail": " + ".join(f"{v:.2f}" for v in C.SLEEVE_TARGET.values())},
        {"label": "MIN_N × MIN_W ≤ 100%", "ok": C.MIN_N * C.MIN_W <= 1,
         "detail": f"{C.MIN_N} × {C.MIN_W:.0%} = {C.MIN_N * C.MIN_W:.0%}"},
        {"label": "Beta band reachable", "ok": reach,
         "detail": f"Shortlist betas span {lo:.2f} – {hi:.2f}" if len(bets) else "no shortlisted betas"},
        {"label": "Estimation history", "ok": len(close) >= C.EST_WINDOW,
         "detail": f"{len(close)} daily bars to {res['last_bar']} · needs {C.EST_WINDOW}"},
        {"label": "Fundamental data coverage", "ok": with_src >= C.MIN_COVERAGE * fetched if fetched else False,
         "detail": f"{with_src} of {fetched} stocks have fundamentals ({', '.join(sorted(set(stk_src))) or 'none'})"},
        {"label": "Blacklist clear", "ok": not any(t in C.BLACKLIST for t in held),
         "detail": f"{sum(1 for t in held if t in C.BLACKLIST)} blacklisted holdings"},
    ]


def execute(refresh=False, no_charts=True, log=_noop, progress=_noop):
    """Run the full pipeline. `progress(stage_idx, detail)` is called as stages complete.

    Raises RuntimeError with a human-readable message when a required stage cannot
    produce a valid result (no data, empty sleeve, infeasible optimisation).
    """
    t_all = time.time()
    C.OUT_DIR.mkdir(parents=True, exist_ok=True)
    stages = []
    lines = []
    _emit = log

    def real_log(msg):
        lines.append(str(msg))
        _emit(msg)

    log = real_log

    def done(i, detail, t0):
        stages.append(dict(id=i + 1, key=STAGE_DEFS[i][0], label=STAGE_DEFS[i][1],
                           detail=detail, status="done", ms=int((time.time() - t0) * 1000)))
        progress(i, detail)

    # ---- 1. universe and prices
    t0 = time.time()
    log("[1/7] Universe and prices")
    uni = data.build_universe()
    log(f"  {len(uni)} candidates")
    close, volume = data.download_prices(list(uni.ticker), force=refresh)
    last_bar = pd.Timestamp(close.index[-1]).date().isoformat()
    done(0, f"{len(uni)} candidates · {len(close)} sessions to {last_bar}", t0)

    # ---- 2. screen
    t0 = time.time()
    log("[2/7] Screen")
    sc = screen.run_screen(uni, close, volume, refresh=refresh)
    pool, shortlist = sc["pool"], sc["shortlist"]
    sc["gate_report"].to_csv(C.OUT_DIR / "gate_report.csv")
    log(f"  {len(pool)} passed the gates; {len(shortlist)} shortlisted")
    counts = pool.loc[shortlist].groupby("sleeve").size()
    for s in C.SLEEVE_TARGET:
        if counts.get(s, 0) == 0:
            raise RuntimeError(f"No shortlisted names for sleeve '{s}'. See outputs/gate_report.csv for why names failed.")
    fails = sc["gate_report"]
    top_reason = (fails.loc[fails.status == "FAIL", "reasons"].str.split(";").str[0].str.strip()
                  .replace("", np.nan).dropna().value_counts())
    reason_txt = f" · top fail: {top_reason.index[0]} ({int(top_reason.iloc[0])})" if len(top_reason) else ""
    done(1, f"{len(pool)} pass · {int((fails.status == 'FAIL').sum())} fail{reason_txt}", t0)

    # ---- 3. score / stability (part of screen output; timed separately for the UI)
    t0 = time.time()
    done(2, f"{len(shortlist)} shortlisted · {C.STABILITY_DRAWS} noise draws", t0)

    # ---- 4. estimate mu, Sigma, beta
    t0 = time.time()
    log("[3/7] Estimate mu, Sigma, beta")
    names = shortlist + ["SPY"]
    rets = estimate.asset_returns(close, names)
    Sigma, delta = estimate.shrunk_cov(rets)
    beta = estimate.betas(rets)
    meta = pool.loc[shortlist, ["sleeve", "kind"]].copy()
    sleeve_all = meta["sleeve"].reindex(names).fillna("benchmark")
    mu = estimate.expected_returns(rets, beta, sc["stats"], sleeve_all)
    log(f"  Ledoit-Wolf shrinkage intensity {delta:.3f}; {len(rets)} daily observations")
    done(3, f"Ledoit-Wolf delta {delta:.3f} · {len(rets)} obs", t0)

    # ---- 5. optimise
    t0 = time.time()
    log("[4/7] Optimise")
    res = {o: optimize.optimize_portfolio(o, mu, Sigma, meta, beta) for o in ("max_g", "min_var", "max_sharpe")}
    if res["max_g"] is None:
        raise RuntimeError("Optimiser found no feasible portfolio. Likely the beta band is unreachable with this "
                           "shortlist. Check betas in outputs/shortlist.csv or widen C.BETA_LO/C.BETA_HI.")
    w = res["max_g"]["weights"].sort_values(ascending=False)
    for n in res["max_g"]["notes"]:
        log("  note: " + n)
    pd.concat({"mu": mu, "beta": beta}, axis=1).to_csv(C.OUT_DIR / "mu_beta.csv")
    pool.loc[shortlist].to_csv(C.OUT_DIR / "shortlist.csv")
    st_g = optimize.portfolio_stats(w, mu, Sigma, beta)
    done(4, f"max g · {len(w)} positions · beta {st_g['beta']:.2f}", t0)

    # ---- 6. trade tickets
    t0 = time.time()
    log("[5/7] Trade tickets")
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
    deployed = float(table["est_cost"].sum())
    log(f"  {len(table)} tickets; cash left ${real['cash']:,.0f}")
    done(5, f"{len(table)} tickets · ${deployed / 1000:,.1f}k deployed", t0)

    # ---- 7. risk report
    t0 = time.time()
    log("[6/7] Risk report")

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
    naive = pd.concat([pd.Series({"SPY": 0.6}), pd.Series(0.4 / len(dnames), index=dnames)])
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

    if not no_charts:
        try:
            pts = {k: (v["vol"], v["mu"]) for k, v in comp.iterrows() if k in
                   ("CHOSEN (max growth g)", "Min variance", "Max Sharpe", "SPY 100%", "Equal weight (same names)")}
            plots.frontier(fr, pts, C.OUT_DIR / "frontier.png")
            plots.mc_hist(ev["_end"], ev["VaR95_$"], ev["CVaR95_$"], C.OUT_DIR / "mc_distribution.png")
            plots.ruin(ruin, C.OUT_DIR / "ruin.png")
            plots.logit(C.OUT_DIR / "logit_illustration.png")
        except Exception as e:  # charts are optional artefacts
            log("  charts skipped: " + str(e))

    log("[7/7] Excel workbook")
    tickets.write_excel(C.OUT_DIR / "portfolio_workbook.xlsx", {
        "Trades": table, "Comparison": comp, "Ruin": ruin, "HistRisk": pd.Series(hist, name="value").to_frame(),
        "Frontier": fr, "Shortlist": pool.loc[shortlist].drop(columns=["gate_summary"]),
        "GateReport": sc["gate_report"],
        "Theory": pd.DataFrame(T.REGISTRY, columns=["formula", "source", "where", "role"])})
    done(6, f"{C.MC_PATHS:,} paths · t({C.T_DOF}) · CVaR ${ev['CVaR95_$']:,.0f}", t0)

    out = dict(
        started=t_all, durationMs=int((time.time() - t_all) * 1000),
        universe=uni, close=close, volume=volume, last_bar=last_bar,
        sc=sc, pool=pool, shortlist=shortlist, gate_report=sc["gate_report"],
        names=names, rets=rets, Sigma=Sigma, delta=delta, beta=beta, mu=mu, meta=meta,
        opt=res, w=w, prices=prices, shares=shares, real=real, loo=loo, table=table,
        comp=comp, evals=evals, ruin=ruin, hist=hist, frontier=fr, port_rets=port_rets,
        stages=stages, log=lines, refresh=refresh,
    )
    srcs = sc["gate_report"]["source"].dropna() if "source" in sc["gate_report"].columns else pd.Series(dtype=object)
    asof = sc["gate_report"]["as_of"].dropna() if "as_of" in sc["gate_report"].columns else pd.Series(dtype=object)
    real_src = sorted({s for s in srcs if not str(s).startswith("no ")})
    out["info_stats"] = {
        "source": " + ".join(real_src) or "unavailable",
        "as_of": str(asof.max()) if len(asof) else None,
        "tickers": int(sc["gate_report"]["source"].notna().sum()) if "source" in sc["gate_report"].columns else 0,
    }
    out["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    out["finishedTs"] = time.time()
    out["outputs"] = _outputs()
    out["preflight"] = _preflight(out)
    return out


def console_summary(res, log=print):
    """Human-readable summary identical in substance to the original run_all.py output."""
    table, comp, ruin, ev = res["table"], res["comp"], res["ruin"], res["evals"]["CHOSEN (max growth g)"]
    st, real, w = ev["_stats"], res["real"], res["w"]
    log("\n" + "=" * 78)
    log("PROPOSED PORTFOLIO")
    log(table[["ticker", "sleeve", "shares", "limit_price", "target_w", "actual_w", "beta", "checks"]].to_string(index=False))
    log(f"\nHoldings {len(w)} | cash left ${real['cash']:,.0f} | realised beta {real['beta']:.2f} "
        f"(band {C.BETA_LO}-{C.BETA_HI})")
    for s, tgt in C.SLEEVE_TARGET.items():
        d = real["sleeve"].get(s, 0) - tgt
        log(f"  {s:10s} {real['sleeve'].get(s, 0):6.1%} vs {tgt:.0%}  "
            + ("OK" if abs(d) <= C.DRIFT_BAND else "OUTSIDE +/-3% BAND"))
    log(f"\nAnnual mu {st['mu']:.2%}  vol {st['vol']:.2%}  g {st['g']:.2%}  Sharpe {st['sharpe']:.2f}")
    log(f"{C.HORIZON_DAYS}-day simulated (Student-t, nu={C.T_DOF}): VaR95 ${ev['VaR95_$']:,.0f}, "
        f"CVaR95 ${ev['CVaR95_$']:,.0f}, P(end < $100k) {ev['P(end<100k)']:.1%}")
    log("\nComparison:")
    log(comp[["mu", "vol", "g", "beta", "CVaR95_$", "P(end<100k)", "PT_certainty_equiv_%"]].to_string(
        float_format=lambda x: f"{x:,.3f}"))
    log("\nRuin / floor-breach probabilities:")
    log(ruin.to_string(index=False, float_format=lambda x: f"{x:.3f}"))
    todo = table[table.checks != ""][["ticker", "checks"]]
    if len(todo):
        log("\nDO THESE BEFORE TRADING:")
        log(todo.to_string(index=False))
    log(f"\nFiles are in {C.OUT_DIR}")
