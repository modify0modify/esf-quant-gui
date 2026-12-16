import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import config as C
import theory as T


def frontier(fr, points, path):
    fig, ax = plt.subplots(figsize=(7, 5))
    if len(fr):
        ax.plot(fr["vol"] * 100, fr["ret"] * 100, "-", color="gray", label="Efficient frontier (same constraints)")
    for name, (v, r) in points.items():
        ax.scatter(v * 100, r * 100, s=60, label=name)
    ax.set_xlabel("Volatility (% p.a.)")
    ax.set_ylabel("Expected return (% p.a.)")
    ax.legend(fontsize=8)
    ax.grid(alpha=.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def mc_hist(end, var, cvar, path):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    ax.hist(end, bins=80, density=True, color="#4C9F70", alpha=.8)
    ax.axvline(C.CAPITAL, color="k", ls="--", label="$100k start")
    ax.axvline(C.CAPITAL - var, color="orange", label=f"VaR95 (loss ${var:,.0f})")
    ax.axvline(C.CAPITAL - cvar, color="red", label=f"CVaR95 (loss ${cvar:,.0f})")
    ax.set_xlabel(f"Portfolio value after {C.HORIZON_DAYS} trading days ($)")
    ax.set_ylabel("Density")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def ruin(df, path):
    fig, ax = plt.subplots(figsize=(7, 4.5))
    x = np.arange(len(df))
    ax.bar(x - .2, df["barrier_formula_horizon"], .2, label="Barrier formula")
    ax.bar(x, df["monte_carlo_t"], .2, label="Monte Carlo (t)")
    ax.bar(x + .2, df["bound_infinite_horizon"], .2, label="exp(-Rx), infinite horizon")
    ax.set_xticks(x)
    ax.set_xticklabels(df["floor"])
    ax.set_ylabel("P(touch floor)")
    ax.set_xlabel("Floor vs $100k start")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def logit(path):
    g = np.linspace(0, 3, 100)
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for dp in (0.0, 0.5, 1.0):
        ax.plot(g, T.p_green(g, d_price=dp), label=f"green price premium = {dp:.1f}")
    ax.set_xlabel("gamma (ESG value coefficient, ASSUMED)")
    ax.set_ylabel("P(consumer buys green)")
    ax.set_title("Multinomial logit: illustration only")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)