import sys, unittest
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config as C
import theory as T
import estimate, optimize, risk


class TestTheory(unittest.TestCase):
    def test_g_matches_realised_log_growth(self):
        rng = np.random.default_rng(0)
        r = np.exp(0.0004 + 0.01 * rng.standard_normal(200_000)) - 1
        mu, var = r.mean() * 252, r.var() * 252
        self.assertAlmostEqual(T.growth_rate(mu, var), np.log1p(r).mean() * 252, delta=2e-3)

    def test_prospect_loss_aversion(self):
        v = T.prospect_value(np.array([1.0, -1.0]))
        self.assertAlmostEqual(float(v[1] / v[0]), -C.PT_LAMBDA)

    def test_p_green(self):
        self.assertAlmostEqual(float(T.p_green(0.0)), 0.5)
        self.assertGreater(float(T.p_green(1.0)), float(T.p_green(0.5)))

    def test_ruin_properties(self):
        g, v, Tn = 0.08, 0.01, 13 / 252
        self.assertAlmostEqual(T.ruin_finite(g, v, Tn, 0.0), 1.0)
        a, b = T.ruin_finite(g, v, Tn, 0.02), T.ruin_finite(g, v, Tn, 0.10)
        self.assertGreater(a, b)
        self.assertLessEqual(a, T.ruin_bound_inf(g, v, 0.02) + 1e-9)
        self.assertAlmostEqual(T.ruin_bound_inf(g, v, 0.05), np.exp(-2 * g / v * -np.log(0.95)))

    def test_var_cvar(self):
        loss = np.random.default_rng(1).standard_normal(100_000)
        var, cvar = T.var_cvar(loss, 0.95)
        self.assertGreater(cvar, var)
        self.assertAlmostEqual(var, 1.645, delta=0.05)

    def test_garch_formula(self):
        self.assertAlmostEqual(T.garch_next_variance(0.1, 0.1, 0.8, 2.0, 1.0), 0.1 + 0.4 + 0.8)


class TestRiskModel(unittest.TestCase):
    def test_t_shocks_unit_variance_and_fat_tails(self):
        x = risk.std_t_shocks(np.random.default_rng(3), 100_000, 1, 2, 5)[:, 0, :]
        self.assertAlmostEqual(float(x[:, 0].var()), 1.0, delta=0.05)
        self.assertGreater(float(pd.Series(x[:, 0]).kurt()), 1.0)
        self.assertGreater(float(np.corrcoef(x[:, 0] ** 2, x[:, 1] ** 2)[0, 1]), 0.05)  # tail dependence

    def test_simulated_correlation(self):
        S = np.array([[0.04, 0.03 * 0.6 * 2 / 2 * 1.0], [0.018, 0.09]])
        S = np.array([[0.04, 0.036], [0.036, 0.09]])
        L = risk._chol(S / 252)
        eps = risk.std_t_shocks(np.random.default_rng(4), 100_000, 1, 2, 5)[:, 0, :] @ L.T
        self.assertAlmostEqual(float(np.corrcoef(eps.T)[0, 1]), 0.6, delta=0.03)

    def test_shrunk_cov_is_pd_and_keeps_variances(self):
        rng = np.random.default_rng(5)
        X = pd.DataFrame(rng.standard_normal((300, 10)) * 0.01, columns=list("abcdefghij"))
        S, delta = estimate.shrunk_cov(X)
        self.assertTrue(np.all(np.linalg.eigvalsh(S.values) > 0))
        np.testing.assert_allclose(np.diag(S.values), X.values.var(0) * 252, rtol=1e-6)
        self.assertTrue(0 <= delta <= 1)


class TestOptimizer(unittest.TestCase):
    def test_constraints(self):
        rng = np.random.default_rng(7)
        spec = [("defensive", "etf", 6, 0.05, 0.1), ("core", "etf", 2, 0.15, 1.0), ("core", "stock", 8, 0.22, 0.9),
                ("thematic", "etf", 2, 0.30, 1.2), ("thematic", "stock", 6, 0.35, 1.2)]
        rows, vols, bet = [], [], []
        for s, k, n, v, b in spec:
            for i in range(n):
                rows.append((f"{s[:3]}{k[0]}{i}", s, k))
                vols.append(v * rng.uniform(0.8, 1.2))
                bet.append(b + rng.normal(0, 0.05))
        meta = pd.DataFrame(rows, columns=["ticker", "sleeve", "kind"]).set_index("ticker")
        vols = np.array(vols)
        N = len(meta)
        corr = 0.4 * np.ones((N, N)) + 0.6 * np.eye(N)
        Sigma = pd.DataFrame(np.outer(vols, vols) * corr, index=meta.index, columns=meta.index)
        beta = pd.Series(bet, index=meta.index)
        mu = C.RF + beta * C.ERP + rng.normal(0, 0.01, N)
        res = optimize.optimize_portfolio("max_g", mu, Sigma, meta, beta)
        self.assertIsNotNone(res)
        w = res["weights"]
        self.assertAlmostEqual(float(w.sum()), 1.0, places=5)
        self.assertLessEqual(len(w), C.MAX_N)
        self.assertTrue((w >= C.MIN_W - 1e-4).all())
        for s, t in C.SLEEVE_TARGET.items():
            sw = w[[x for x in w.index if meta.at[x, "sleeve"] == s]].sum()
            self.assertTrue(t - C.OPT_TOL - 1e-3 <= sw <= t + C.OPT_TOL + 1e-3, (s, sw))
        for x in w.index:
            self.assertLessEqual(w[x], C.MAX_W[(meta.at[x, "sleeve"], meta.at[x, "kind"])] + 1e-6)
        b = float((w * beta[w.index]).sum())
        self.assertTrue(C.BETA_LO - 1e-3 <= b <= C.BETA_HI + 1e-3, b)


if __name__ == "__main__":
    unittest.main()