"""Hard gates -> sleeve scoring -> correlation de-duplication -> stability test."""
import numpy as np
import pandas as pd
from scipy.stats import kurtosis
import config as C
import data


# ---------------------------------------------------------------- price statistics
def price_stats(close, volume):
    volume = volume.reindex(columns=close.columns)
    win = close.tail(C.EST_WINDOW)
    coverage = win.notna().mean()
    cl = win.ffill(limit=5)
    complete = (coverage >= C.MIN_COVERAGE) & cl.notna().all() & (len(win) >= C.EST_WINDOW)
    rets = cl.pct_change()
    rb = rets["SPY"]
    full = close.ffill(limit=5)
    st = pd.DataFrame(index=close.columns)
    st["coverage"] = coverage
    st["complete"] = complete
    st["ann_vol"] = rets.tail(252).std() * np.sqrt(C.TRADING_DAYS)
    st["kurt"] = rets.apply(lambda s: kurtosis(s.dropna()) if s.notna().sum() > 30 else np.nan)
    st["adv"] = (close * volume).tail(60).median()
    st["beta"] = rets.apply(lambda s: s.cov(rb)) / rb.var()
    st["mom_12_1"] = full.iloc[-22] / full.iloc[-253] - 1 if len(full) > 253 else np.nan
    st["sma200_gap"] = full.iloc[-1] / full.tail(C.SMA_DAYS).mean() - 1
    last252 = full.tail(252)
    st["max_dd_1y"] = (last252 / last252.cummax() - 1).min()
    st["last_price"] = full.iloc[-1]
    return st


def _f(x, fmt):
    return "n/a" if x is None or (isinstance(x, float) and np.isnan(x)) else format(x, fmt)


def gate_summary(r):
    parts = [f"ADV ${_f(r['adv'] / 1e6, ',.0f')}M", f"vol {_f(r['ann_vol'], '.0%')}"]
    if r["kind"] == "stock":
        parts += [f"excess kurtosis {_f(r['kurt'], '.1f')}", f"margin {_f(r['profit_margin'], '.0%')}",
                  f"ROE {_f(r['roe'], '.0%')}", f"D/E {_f(r['de'], '.2f')}",
                  f"yield {_f(r['div_yield'], '.1%')}"]
    else:
        parts += [f"yield {_f(r['div_yield'], '.1%')}", f"expense {_f(r['expense'], '.2%')}"]
    parts.append("not in excluded industries")
    return "; ".join(parts)


# ---------------------------------------------------------------- features and scores
def build_features(p):
    f = pd.DataFrame(index=p.index)
    f["neg_vol"] = -p["ann_vol"]
    f["neg_abs_beta"] = -p["beta"].abs()
    f["max_dd_1y"] = p["max_dd_1y"]
    f["yield"] = p["div_yield"]
    f["neg_expense"] = -p["expense"]
    f["mission"] = p["mission_fit"]
    f["roe"] = p["roe"]
    f["profit_margin"] = p["profit_margin"]
    f["neg_leverage"] = -p["de"]
    f["neg_payout"] = -p["payout"]
    f["esg_evidence"] = p["esg_evidence"]
    f["mom_12_1"] = p["mom_12_1"]
    f["rev_growth"] = p["rev_growth"]
    return f


def _z(s):
    sd = s.std(ddof=0)
    if not np.isfinite(sd) or sd == 0:
        return s * 0.0
    return ((s - s.mean()) / sd).clip(-2.5, 2.5)


def score_pool(pool, feats, perturb=None):
    score = pd.Series(0.0, index=pool.index)
    for (sleeve, kind), g in pool.groupby(["sleeve", "kind"]):
        for metric, wt in C.SCORE_WEIGHTS[sleeve].items():
            if perturb:
                wt = wt * perturb[(sleeve, metric)]
            z = _z(feats.loc[g.index, metric]).fillna(0.0)
            score.loc[g.index] += wt * z
    return score


def select(pool, corr):
    """Top-K per (sleeve, kind) by score, skipping near-duplicates (corr > rho)."""
    kept, dup = [], {}
    for (sleeve, kind), g in pool.groupby(["sleeve", "kind"]):
        K, rho = C.SHORTLIST_K[(sleeve, kind)], C.DEDUP_RHO[sleeve]
        chosen = []
        for t in g.sort_values("score", ascending=False).index:
            if len(chosen) >= K:
                break
            partner = next((c for c in chosen if corr.loc[t, c] > rho), None)
            if partner:
                dup[t] = partner
            else:
                chosen.append(t)
        kept += chosen
    return kept, dup


def stability(pool, feats, corr, seed=C.SEED):
    """Re-rank with every score weight perturbed +/-20%; frequency each name stays shortlisted."""
    rng = np.random.default_rng(seed)
    hits = pd.Series(0.0, index=pool.index)
    for _ in range(C.STABILITY_DRAWS):
        pert = {(s, m): rng.uniform(1 - C.STABILITY_NOISE, 1 + C.STABILITY_NOISE)
                for s in C.SCORE_WEIGHTS for m in C.SCORE_WEIGHTS[s]}
        p2 = pool.copy()
        p2["score"] = score_pool(p2, feats, pert)
        kept, _ = select(p2, corr)
        hits[kept] += 1
    return hits / C.STABILITY_DRAWS


# ---------------------------------------------------------------- main screen
def run_screen(universe, close, volume, refresh=False):
    stats = price_stats(close, volume)
    u = universe.set_index("ticker").join(stats)
    u["complete"] = u["complete"].astype("boolean").fillna(False).astype(bool)
    u["reasons"] = ""

    def flag(mask, text):
        u.loc[mask, "reasons"] += text + "; "

    # ---- Stage A: price-based gates
    flag(~u["complete"], "price history incomplete (<98% coverage or <504 days)")
    flag(u["adv"] < u["kind"].map(C.MIN_ADV), "liquidity")
    cap = pd.Series([C.VOL_CAP.get((s, k), 0.5) for s, k in zip(u.sleeve, u.kind)], index=u.index)
    flag(u["ann_vol"] > cap, "volatility cap")
    flag((u.kind == "stock") & (u["kurt"] > C.MAX_KURT), "excess kurtosis")
    flag(u.index.isin(C.BLACKLIST), "manual blacklist")
    if u.loc["SPY", "reasons"]:
        raise RuntimeError("SPY benchmark data failed its checks: " + u.loc["SPY", "reasons"])

    # ---- Stage B: fundamentals and exclusions
    okA = (u.reasons == "") & (u.sleeve != "benchmark")
    etfs = list(u.index[okA & (u.kind == "etf")])
    stk = u[okA & (u.kind == "stock")].assign(c=lambda d: d.curated.astype(int))
    stk = stk.sort_values(["c", "adv"], ascending=False)
    fetch = etfs + list(stk.index[:C.MAX_FUNDAMENTAL_FETCH])
    print(f"  fetching fundamentals for {len(fetch)} tickers (cached after the first run)")
    info = data.fetch_info(fetch, force=refresh, universe=u.reset_index(), prices=u["last_price"])
    u = u.join(info)
    flag(okA & (u.kind == "stock") & ~u.index.isin(fetch), "not fetched (beyond limit)")

    ok2 = (u.reasons == "") & (u.sleeve != "benchmark")
    sector = u["sector"].fillna("")
    txt = (sector + " " + u["industry"].fillna("") + " " + u["name"].fillna("")).str.lower()
    hit = txt.apply(lambda s: any(k in s for k in C.EXCLUDE_KEYWORDS)) | (sector.str.lower() == "energy")
    flag(ok2 & hit, "excluded industry")

    stocks = (u.reasons == "") & (u.kind == "stock") & (u.sleeve != "benchmark")
    core = stocks & (u.sleeve == "core")
    fin = sector.str.contains("Financial")
    flag(stocks & ~(u.profit_margin > 0), "not profitable / no data")
    flag(core & ~(u.roe >= C.MIN_ROE_CORE), "ROE below minimum / missing")
    flag(stocks & ~fin & (u.de > C.MAX_DE), "leverage")
    flag(core & ~(u.div_yield >= C.MIN_YIELD_CORE), "yield below minimum / missing")
    flag(core & (u.payout > C.MAX_PAYOUT), "payout unsustainable")

    # ---- Score, de-duplicate, test stability
    pool = u[(u.reasons == "") & (u.sleeve != "benchmark")].copy()
    rets = close[pool.index].ffill(limit=5).tail(C.EST_WINDOW + 1).pct_change().dropna()
    corr = rets.corr()
    feats = build_features(pool)
    pool["score"] = score_pool(pool, feats)
    grp = pool.groupby(["sleeve", "kind"])["score"]
    pool["rank_in_group"] = grp.rank(ascending=False, method="first")
    pool["group_size"] = grp.transform("size")
    shortlist, dup = select(pool, corr)
    pool["stability"] = stability(pool, feats, corr)
    pool["gate_summary"] = pool.apply(gate_summary, axis=1)

    gate_report = u.copy()
    gate_report["status"] = np.where(gate_report.reasons == "", "PASS", "FAIL")
    gate_report["shortlisted"] = gate_report.index.isin(shortlist)
    beaten = {}
    for t, partner in dup.items():
        beaten.setdefault(partner, []).append(t)
    return dict(stats=stats, pool=pool, shortlist=shortlist, dup=dup, beaten=beaten,
                gate_report=gate_report, corr=corr)