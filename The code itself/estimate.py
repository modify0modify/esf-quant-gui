"""Returns, shrunk covariance, betas, expected returns."""
import numpy as np
import pandas as pd
import config as C


def asset_returns(close, names):
    px = close[names].ffill(limit=5).tail(C.EST_WINDOW + 1)
    return px.pct_change().dropna()


def _lw(Z):
    """Ledoit-Wolf shrinkage of the sample covariance of Z toward mu*I (Ledoit & Wolf 2004)."""
    T, N = Z.shape
    Z = Z - Z.mean(0)
    S = Z.T @ Z / T
    mu = np.trace(S) / N
    d2 = np.sum((S - mu * np.eye(N)) ** 2) / N
    b2 = (np.sum(np.sum(Z ** 2, axis=1) ** 2) - T * np.sum(S ** 2)) / T ** 2 / N
    b2 = min(b2, d2)
    delta = b2 / d2 if d2 > 0 else 0.0
    return delta * mu * np.eye(N) + (1 - delta) * S, float(delta)


def shrunk_cov(rets):
    """Annualised covariance. Shrinkage acts on the correlation structure, so each asset keeps
    its own sample variance (stops bond-ETF variance being inflated toward the stock average)."""
    X = rets.values
    sd = X.std(axis=0)
    Z = (X - X.mean(0)) / sd
    S, delta = _lw(Z)
    d = np.sqrt(np.diag(S))
    R = S / np.outer(d, d)
    Sigma = R * np.outer(sd, sd) * C.TRADING_DAYS
    return pd.DataFrame(Sigma, index=rets.columns, columns=rets.columns), delta


def betas(rets, bench="SPY"):
    rb = rets[bench]
    return rets.apply(lambda s: s.cov(rb)) / rb.var()


def expected_returns(rets, beta, stats, sleeve):
    """ARITHMETIC annual expected return (so that g = mu - s^2/2 is not double-penalised):
    mu = w*CAPM + (1-w)*clipped historical arithmetic mean + small within-sleeve momentum tilt."""
    hist = (rets.mean() * C.TRADING_DAYS).clip(-0.10, 0.25)
    capm = C.RF + beta * C.ERP
    capm = capm + np.where(sleeve.reindex(capm.index) == "defensive", C.DEF_PREMIUM, 0.0)
    mom = stats["mom_12_1"].reindex(capm.index)
    z = mom.groupby(sleeve.reindex(capm.index)).transform(
        lambda s: ((s - s.mean()) / s.std(ddof=0)) if s.std(ddof=0) > 0 else s * 0.0)
    tilt = C.MOM_TILT * z.clip(-2, 2).fillna(0.0)
    return C.W_CAPM * capm + (1 - C.W_CAPM) * hist + tilt