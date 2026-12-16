"""Constrained portfolio optimisation (SLSQP). Primary objective: maximise g = w'mu - 0.5 w'Sigma w."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
import config as C
import theory as T

SCALE = 100.0


def portfolio_stats(w, mu, Sigma, beta):
    idx = w.index
    wv = w.values
    mu_p = float(wv @ mu.loc[idx].values)
    var = T.portfolio_variance(wv, Sigma.loc[idx, idx].values)
    return dict(mu=mu_p, var=var, vol=float(np.sqrt(var)), g=T.growth_rate(mu_p, var),
                beta=float(wv @ beta.loc[idx].values), sharpe=(mu_p - C.RF) / np.sqrt(var))


def _linear(meta, beta, active):
    sl = meta.loc[active, "sleeve"].values
    rows, lo, hi = [], [], []
    for s, tgt in C.SLEEVE_TARGET.items():
        rows.append((sl == s).astype(float))
        lo.append(tgt - C.OPT_TOL)
        hi.append(tgt + C.OPT_TOL)
    rows.append(beta.loc[active].values.astype(float))
    lo.append(C.BETA_LO)
    hi.append(C.BETA_HI)
    return np.array(rows), np.array(lo), np.array(hi)


def _solve(objective, mu, Sigma, meta, beta, active, ridge, lb_floor=0.0, extra=None):
    n = len(active)
    sl = meta.loc[active, "sleeve"].values
    if any(not (sl == s).any() for s in C.SLEEVE_TARGET):
        return None
    caps = np.array([C.MAX_W[(meta.at[a, "sleeve"], meta.at[a, "kind"])] for a in active])
    m = mu.loc[active].values.astype(float)
    S = Sigma.loc[active, active].values.astype(float)
    A, lo, hi = _linear(meta, beta, active)
    if extra is not None:
        A = np.vstack([A, extra[0].loc[active].values])
        lo = np.append(lo, extra[1])
        hi = np.append(hi, np.inf)

    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1.0, "jac": lambda w: np.ones(n)}]
    for row, l, h in zip(A, lo, hi):
        if np.isfinite(l):
            cons.append({"type": "ineq", "fun": lambda w, r=row, l=l: r @ w - l, "jac": lambda w, r=row: r})
        if np.isfinite(h):
            cons.append({"type": "ineq", "fun": lambda w, r=row, h=h: h - r @ w, "jac": lambda w, r=row: -r})

    if objective == "max_g":
        f = lambda w: SCALE * (-(m @ w - 0.5 * w @ S @ w) + ridge * (w @ w))
        j = lambda w: SCALE * (-(m - S @ w) + 2 * ridge * w)
    elif objective == "min_var":
        f = lambda w: SCALE * (w @ S @ w + ridge * (w @ w))
        j = lambda w: SCALE * (2 * S @ w + 2 * ridge * w)
    elif objective == "max_ret":
        f = lambda w: SCALE * (-(m @ w) + ridge * (w @ w))
        j = lambda w: SCALE * (-m + 2 * ridge * w)
    elif objective == "max_sharpe":
        f = lambda w: SCALE * (-(m @ w - C.RF) / np.sqrt(w @ S @ w) + ridge * (w @ w))
        j = None
    else:
        raise ValueError(objective)

    w0 = np.zeros(n)
    for s, t in C.SLEEVE_TARGET.items():
        w0[sl == s] = t / (sl == s).sum()
    w0 = np.minimum(w0, caps)
    w0 = w0 / w0.sum()
    res = minimize(f, w0, jac=j, bounds=[(lb_floor, c) for c in caps], constraints=cons,
                   method="SLSQP", options={"maxiter": 1000, "ftol": 1e-12})
    w = np.clip(res.x, lb_floor, caps)
    viol = max(abs(w.sum() - 1.0), float(np.max(lo - A @ w)), float(np.max(A @ w - hi)), 0.0)
    return dict(w=pd.Series(w, index=active), ok=bool(viol < 1e-4), viol=viol, msg=str(res.message))


def optimize_portfolio(objective, mu, Sigma, meta, beta):
    """Optimise, then prune names below MIN_W / above MAX_N, escalating the ridge until
    the name count lands in [MIN_N, MAX_N]. Returns None if nothing feasible is found."""
    names = list(meta.index)
    best, notes = None, []
    for ridge in C.RIDGE_SCHEDULE:
        active = names[:]
        last = None
        while True:
            r = _solve(objective, mu, Sigma, meta, beta, active, ridge)
            if r is None or not r["ok"]:
                notes.append(f"ridge {ridge}: solve failed with {len(active)} names"
                             + (f" ({r['msg']}, viol {r['viol']:.1e})" if r else " (empty sleeve)"))
                break
            last = r
            w = r["w"]
            small = w[w < C.MIN_W - 1e-4]
            if len(active) <= C.MAX_N and small.empty:
                break
            tiny = w[w < C.MIN_W / 2]
            drop = list(tiny.index) if len(tiny) else [w.idxmin()]
            active = [a for a in active if a not in drop]
        if last is None:
            continue
        w = last["w"]
        keep = [a for a in w.index if w[a] >= C.MIN_W - 1e-4]
        if len(keep) == len(w):
            pol = _solve(objective, mu, Sigma, meta, beta, list(w.index), ridge, lb_floor=C.MIN_W)
            if pol is not None and pol["ok"]:
                w = pol["w"]
        w = w.where(w > 1e-6, 0.0)
        w = (w / w.sum())
        w = w[w > 0]
        cand = dict(weights=w, ridge=ridge, notes=notes)
        n = len(w)
        if C.MIN_N <= n <= C.MAX_N:
            return cand
        if best is None or abs(n - 15) < abs(len(best["weights"]) - 15):
            best = cand
            best["notes"] = notes + [f"name count {n} outside [{C.MIN_N},{C.MAX_N}] at ridge {ridge}"]
    return best


def frontier(mu, Sigma, meta, beta, n=15):
    names = list(meta.index)
    lo = _solve("min_var", mu, Sigma, meta, beta, names, 1e-4)
    hi = _solve("max_ret", mu, Sigma, meta, beta, names, 1e-4)
    if not (lo and hi and lo["ok"] and hi["ok"]):
        return pd.DataFrame()
    mun = mu.loc[names]
    rows = []
    for t in np.linspace(lo["w"] @ mun, hi["w"] @ mun, n):
        r = _solve("min_var", mu, Sigma, meta, beta, names, 1e-4, extra=(mun, t - 1e-6))
        if r and r["ok"]:
            s = portfolio_stats(r["w"], mu, Sigma, beta)
            rows.append(dict(ret=s["mu"], vol=s["vol"], g=s["g"]))
    return pd.DataFrame(rows)


def leave_one_out(w, mu, Sigma, beta, meta):
    base = portfolio_stats(w, mu, Sigma, beta)
    rows = []
    for t in w.index:
        sl = meta.at[t, "sleeve"]
        same = [x for x in w.index if meta.at[x, "sleeve"] == sl]
        peers = [x for x in same if x != t]
        if not peers:
            rows.append(dict(ticker=t, g_contrib=np.nan, vol_contrib=np.nan, beta_contrib=np.nan))
            continue
        w2 = w.drop(t).copy()
        w2[peers] *= w[same].sum() / w2[peers].sum()
        s = portfolio_stats(w2, mu, Sigma, beta)
        rows.append(dict(ticker=t, g_contrib=base["g"] - s["g"], vol_contrib=base["vol"] - s["vol"],
                         beta_contrib=base["beta"] - s["beta"]))
    return pd.DataFrame(rows).set_index("ticker")