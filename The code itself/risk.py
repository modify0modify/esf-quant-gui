"""Monte Carlo (multivariate Student-t and GBM), VaR/CVaR, ruin, prospect theory."""
import numpy as np
import pandas as pd
from scipy.stats import kurtosis
import config as C
import theory as T
import optimize


def _chol(S):
    try:
        return np.linalg.cholesky(S)
    except np.linalg.LinAlgError:
        vals, vecs = np.linalg.eigh(S)
        return np.linalg.cholesky(vecs @ np.diag(np.clip(vals, 1e-10, None)) @ vecs.T)


def std_t_shocks(rng, n, days, k, nu=C.T_DOF):
    """Uncorrelated, unit-variance shocks with ONE shared chi-square mixing draw per path-day,
    so assets crash together (tail dependence). Var[t_nu] = nu/(nu-2), hence the sqrt((nu-2)/W)."""
    z = rng.standard_normal((n, days, k))
    w = rng.chisquare(nu, size=(n, days, 1))
    return z * np.sqrt((nu - 2) / w)


def simulate_paths(w, mu, Sigma, days=C.HORIZON_DAYS, n=C.MC_PATHS, nu=C.T_DOF, seed=C.SEED):
    """Buy-and-hold portfolio value paths, shape (n, days+1), in dollars."""
    rng = np.random.default_rng(seed)
    k = len(w)
    L = _chol(Sigma / C.TRADING_DAYS)
    eps = std_t_shocks(rng, n, days, k, nu) @ L.T
    r = np.maximum(mu / C.TRADING_DAYS + eps, -0.99)
    cum = np.cumprod(1 + r, axis=1)
    cum = np.concatenate([np.ones((n, 1, k)), cum], axis=1)
    return C.CAPITAL * (cum @ w)


def simulate_gbm_terminal(w, mu, Sigma, days=C.HORIZON_DAYS, n=C.MC_PATHS, seed=C.SEED):
    """Correlated GBM closed form: log-return = (mu - s^2/2)T + sqrt(T) L Z."""
    rng = np.random.default_rng(seed)
    Tn = days / C.TRADING_DAYS
    L = _chol(Sigma)
    z = rng.standard_normal((n, len(w)))
    logr = (mu - 0.5 * np.diag(Sigma)) * Tn + np.sqrt(Tn) * z @ L.T
    return C.CAPITAL * (np.exp(logr) @ w)


def hist_risk(port_rets, h=C.HORIZON_DAYS, alpha=C.CVAR_ALPHA):
    v1, c1 = T.var_cvar(-port_rets.values, alpha)
    cum = np.expm1(np.log1p(port_rets).rolling(h).sum().dropna())
    vh, ch = T.var_cvar(-cum.values, alpha)
    return {"hist_1d_VaR95": v1, "hist_1d_CVaR95": c1, f"hist_{h}d_VaR95": vh,
            f"hist_{h}d_CVaR95": ch, "excess_kurtosis": float(kurtosis(port_rets.values))}


def ruin_table(g, var_p, paths, days=C.HORIZON_DAYS):
    Tn = days / C.TRADING_DAYS
    pmin = paths.min(axis=1)
    rows = []
    for f in C.RUIN_FLOORS:
        rows.append(dict(floor=f"-{f:.0%}", R=T.adjustment_coefficient(g, var_p),
                         bound_infinite_horizon=T.ruin_bound_inf(g, var_p, f),
                         barrier_formula_horizon=T.ruin_finite(g, var_p, Tn, f),
                         monte_carlo_t=float((pmin <= C.CAPITAL * (1 - f)).mean())))
    return pd.DataFrame(rows)


def evaluate(w_full, mu, Sigma, beta, rets, n=C.MC_PATHS, seed=C.SEED):
    w = w_full[w_full.abs() > 1e-9]
    st = optimize.portfolio_stats(w, mu, Sigma, beta)
    idx = w.index
    paths = simulate_paths(w.values, mu.loc[idx].values, Sigma.loc[idx, idx].values, n=n, seed=seed)
    end = paths[:, -1]
    var, cvar = T.var_cvar(C.CAPITAL - end, C.CVAR_ALPHA)
    gbm_end = simulate_gbm_terminal(w.values, mu.loc[idx].values, Sigma.loc[idx, idx].values, n=n, seed=seed)
    gvar, gcvar = T.var_cvar(C.CAPITAL - gbm_end, C.CVAR_ALPHA)
    ret_pct = (end / C.CAPITAL - 1) * 100
    mv = float(T.prospect_value(ret_pct).mean())
    return {"mu": st["mu"], "vol": st["vol"], "g": st["g"], "beta": st["beta"], "sharpe": st["sharpe"],
            "exp_end_value": float(end.mean()), "VaR95_$": var, "CVaR95_$": cvar,
            "GBM_CVaR95_$": gcvar, "P(end<100k)": float((end < C.CAPITAL).mean()),
            "PT_value": mv, "PT_certainty_equiv_%": T.prospect_ce(mv),
            "_paths": paths, "_end": end, "_stats": st}


def compare(portfolios, mu, Sigma, beta, rets):
    out = {}
    evals = {}
    for name, w in portfolios.items():
        ev = evaluate(w, mu, Sigma, beta, rets)
        evals[name] = ev
        out[name] = {k: v for k, v in ev.items() if not k.startswith("_")}
    return pd.DataFrame(out).T, evals