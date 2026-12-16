"""Pure formula functions. One formula = one function. Every one is unit-tested.
Role: D = decision, G = diagnostic, M = monitor, I = illustration."""
import numpy as np
from scipy.stats import norm
import config as C


def growth_rate(mu_p, var_p):                        # D: g = mu - sigma^2/2
    return mu_p - 0.5 * var_p


def portfolio_variance(w, Sigma):                    # D: sigma_p^2 = w' Sigma w
    w = np.asarray(w, float)
    return float(w @ np.asarray(Sigma) @ w)


def gbm_terminal(S0, mu, sigma, t, z):               # G: S_t = S0 exp((mu - s^2/2)t + s sqrt(t) Z)
    return S0 * np.exp((mu - 0.5 * sigma ** 2) * t + sigma * np.sqrt(t) * z)


def garch_next_variance(omega, alpha, beta, eps_prev, var_prev):   # M: s2_t = w + a e2 + b s2
    return omega + alpha * eps_prev ** 2 + beta * var_prev


def prospect_value(x, alpha=C.PT_ALPHA, beta=C.PT_BETA, lam=C.PT_LAMBDA):   # G
    x = np.asarray(x, float)
    return np.where(x >= 0, np.abs(x) ** alpha, -lam * np.abs(x) ** beta)


def prospect_ce(v, alpha=C.PT_ALPHA, beta=C.PT_BETA, lam=C.PT_LAMBDA):
    """Inverse of the value function: the sure outcome (in x units) with the same value."""
    return float(v ** (1 / alpha)) if v >= 0 else float(-((-v / lam) ** (1 / beta)))


def p_green(gamma, d_price=0.0, d_quality=0.0, b1=-1.0, b2=1.0, esg=1.0):  # I: multinomial logit
    """P = e^Ug / (e^Ug + e^Ut) = 1/(1+exp(-(Ug-Ut))). The epsilon terms (Gumbel) drop out."""
    du = b1 * d_price + b2 * d_quality + gamma * esg
    return 1.0 / (1.0 + np.exp(-du))


def adjustment_coefficient(g, var_p):                # G: R = 2g/sigma^2 for log-wealth BM
    return 2.0 * g / var_p if var_p > 0 else np.inf


def _barrier(floor_frac):
    return -np.log(1.0 - floor_frac)                 # log distance to the floor


def ruin_bound_inf(g, var_p, floor_frac):            # G: psi = exp(-R b), infinite horizon
    b = _barrier(floor_frac)
    if g <= 0:
        return 1.0
    return float(np.exp(-adjustment_coefficient(g, var_p) * b))


def ruin_finite(g, var_p, T, floor_frac):            # G: exact first-passage probability on [0,T]
    b = _barrier(floor_frac)
    if b == 0:
        return 1.0
    s = np.sqrt(var_p)
    a = (-b - g * T) / (s * np.sqrt(T))
    c = (-b + g * T) / (s * np.sqrt(T))
    p = norm.cdf(a) + np.exp(np.clip(-2 * g * b / var_p, -700, 700)) * norm.cdf(c)
    return float(min(1.0, max(0.0, p)))


def var_cvar(loss, alpha=C.CVAR_ALPHA):              # G: VaR and CVaR = E[L | L >= VaR]
    loss = np.asarray(loss, float)
    var = np.quantile(loss, alpha)
    return float(var), float(loss[loss >= var].mean())


REGISTRY = [
    ("Expected geometric growth g = mu - s^2/2", "Quant report 1", "theory.growth_rate; optimize.py", "Decision"),
    ("Portfolio variance w'Sigma w (Ledoit-Wolf)", "Quant report 2.3", "estimate.shrunk_cov; optimize.py", "Decision"),
    ("Sharpe ratio", "Quant report 2.3", "optimize.portfolio_stats; comparison table", "Ranking / comparison"),
    ("Multinomial logit P_green", "Quant report 1.1", "theory.p_green; plots.logit", "Illustration (gamma is an assumption)"),
    ("Prospect-theory value function", "Quant report 1.2", "theory.prospect_value; risk.evaluate", "Diagnostic (client suitability)"),
    ("Ruin bound psi <= exp(-R x), R = 2g/s^2", "Quant report 1.3", "theory.ruin_bound_inf / ruin_finite; risk.ruin_table", "Diagnostic"),
    ("GBM closed form", "Quant report 2.1", "risk.simulate_gbm_terminal", "Baseline simulation"),
    ("Multivariate Student-t Monte Carlo (Cholesky, shared chi-square)", "Spec 3.2", "risk.simulate_paths", "Decision input and diagnostic"),
    ("VaR / CVaR (historical + simulated)", "Quant report 2.2", "theory.var_cvar; risk.py", "Diagnostic"),
    ("Excess kurtosis (scipy.stats.kurtosis)", "Quant report 2.2", "screen.price_stats", "Screen (stocks only)"),
    ("GARCH(1,1)", "Quant report 2.4", "monitor.garch_forecast; theory.garch_next_variance", "Monitor"),
    ("Beta band, sleeve bands, caps, name count", "Spec / IPS", "optimize.py", "Constraints"),
    ("Correlation de-duplication", "Spec", "screen.select", "Screen"),
]