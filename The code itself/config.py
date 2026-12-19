"""Single source of truth. Every parameter lives here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
HOLDINGS_CSV_DIR = DATA_DIR / "holdings_csv"
OUT_DIR = ROOT / "outputs"

# ---------------- Mandate ----------------
CAPITAL = 100_000.0
START_DATE = "2026-12-14"
END_DATE = "2026-12-31"
HORIZON_DAYS = 13            # trading days in the competition window
TRADING_DAYS = 252

SLEEVE_TARGET = {"defensive": 0.40, "core": 0.45, "thematic": 0.15}
DRIFT_BAND = 0.03            # IPS: +/-3% sleeve drift triggers rebalancing
OPT_TOL = 0.01               # optimizer stays within +/-1% so rounding and drift have room
BETA_LO, BETA_HI, BETA_TARGET = 0.50, 0.65, 0.57

# ---------------- Position rules ----------------
MIN_N, MAX_N = 12, 18
MIN_W = 0.02
MAX_W = {("defensive", "etf"): 0.20,
         ("core", "etf"): 0.25, ("core", "stock"): 0.06,
         ("thematic", "etf"): 0.10, ("thematic", "stock"): 0.05}
RIDGE_SCHEDULE = [0.02, 0.1, 0.3, 1.0, 3.0]   # diversification penalty, escalated until MIN_N is met

# ---------------- Return assumptions (UPDATE RF to the current T-bill yield) ----------------
RF = 0.0435
ERP = 0.05                   # equity risk premium assumption
DEF_PREMIUM = 0.005          # term/credit premium added to defensive-sleeve CAPM return
W_CAPM = 0.60                # weight on CAPM vs shrunk historical mean
MOM_TILT = 0.01              # +/-1% return per z-score of 12-1m momentum (within sleeve)

# ---------------- Data ----------------
PRICE_HISTORY = "3y"
EST_WINDOW = 504             # ~2y of daily returns for Sigma, beta
CACHE_HOURS = 12
INFO_TTL_DAYS = 7
INFO_SLEEP = 0.4
MAX_FUNDAMENTAL_FETCH = 120
MIN_COVERAGE = 0.98

# ---------------- Gates ----------------
MIN_ADV = {"stock": 25e6, "etf": 1e6}         # median 60d dollar volume
VOL_CAP = {("defensive", "etf"): 0.09,
           ("core", "etf"): 0.22, ("core", "stock"): 0.32,
           ("thematic", "etf"): 0.42, ("thematic", "stock"): 0.50}
MAX_KURT = 12.0              # excess kurtosis cap, stocks only
MIN_ROE_CORE = 0.08
MAX_DE = 2.5                 # debt/equity ratio (non-financials)
MIN_YIELD_CORE = 0.01
MAX_PAYOUT = 0.85
EXCLUDE_KEYWORDS = ["oil & gas", "oil and gas", "coal", "tobacco", "aerospace & defense",
                    "defense", "casino", "gambling", "gas utilities", "cigarette"]
BLACKLIST = {"XOM", "CVX", "COP", "OXY", "MO", "PM", "BTI", "LMT", "RTX", "NOC", "GD",
             "LVS", "WYNN", "MGM", "CZR", "DKNG"}

# ---------------- Selection ----------------
SHORTLIST_K = {("defensive", "etf"): 8, ("core", "etf"): 3, ("core", "stock"): 12,
               ("thematic", "etf"): 4, ("thematic", "stock"): 8}
DEDUP_RHO = {"defensive": 0.995, "core": 0.85, "thematic": 0.85}
SCORE_WEIGHTS = {
    "defensive": {"neg_vol": 1, "neg_abs_beta": 1, "max_dd_1y": 1, "yield": 1,
                  "neg_expense": 1, "mission": 1},
    "core": {"roe": 1, "profit_margin": 1, "neg_leverage": 1, "yield": 1, "neg_payout": 1,
             "neg_vol": 1, "esg_evidence": 1, "mom_12_1": 0.5, "neg_expense": 0.5},
    "thematic": {"mission": 1, "profit_margin": 1, "rev_growth": 1, "neg_vol": 1,
                 "mom_12_1": 0.5, "neg_expense": 0.5},
}
STABILITY_DRAWS = 200
STABILITY_NOISE = 0.20

# ---------------- Risk model ----------------
MC_PATHS = 20_000
T_DOF = 5
SEED = 42
CVAR_ALPHA = 0.95
RUIN_FLOORS = [0.0, 0.02, 0.05, 0.10]
PT_ALPHA, PT_BETA, PT_LAMBDA = 0.88, 0.88, 2.25

# ---------------- Monitor ----------------
GARCH_SPIKE = 1.5
EWMA_LAMBDA = 0.94
SMA_DAYS = 200

# ---------------- Platform ----------------
PLATFORM_CONFIRMED = {"BGRN", "SUSB", "EAGG", "ICLN"}
STRICT_PLATFORM = False      # True = use ONLY the confirmed ETFs above
BLOCKED = set()              # add any ticker the simulator rejects, then rerun

# ---------------- Universe ----------------
# ticker: (description, mission_fit)
DEFENSIVE_ETFS = {
    "BGRN": ("iShares USD Green Bond ETF", 1),
    "SUSB": ("iShares ESG Aware 1-5Y USD Corporate Bond", 1),
    "EAGG": ("iShares ESG Aware US Aggregate Bond", 1),
    "SUSC": ("iShares ESG Aware USD Corporate Bond", 1),
    "GRNB": ("VanEck Green Bond ETF", 1),
    "VCEB": ("Vanguard ESG US Corporate Bond", 1),
}
CORE_ETFS = {"ESGU": "iShares ESG Aware MSCI USA", "SUSL": "iShares ESG MSCI USA Leaders",
             "USSG": "Xtrackers MSCI USA ESG Leaders", "DSI": "iShares MSCI KLD 400 Social",
             "ESGV": "Vanguard ESG US Stock", "SUSA": "iShares MSCI USA ESG Select"}
THEMATIC_ETFS = {  # ticker: (description, mission tag)
    "ICLN": ("iShares Global Clean Energy", "renewables"),
    "QCLN": ("First Trust NASDAQ Clean Edge Green Energy", "renewables"),
    "TAN": ("Invesco Solar", "renewables"),
    "PHO": ("Invesco Water Resources", "water_grid"),
    "CGW": ("Invesco S&P Global Water", "water_grid"),
    "GRID": ("First Trust NASDAQ Clean Edge Smart Grid", "water_grid"),
    "VEGI": ("iShares MSCI Agriculture Producers", "sustainable_agriculture"),
}
THEMATIC_STOCKS = {
    "NEE": "renewables", "FSLR": "renewables", "ENPH": "renewables", "CWEN": "renewables",
    "ORA": "renewables", "AWK": "water_grid", "XYL": "water_grid", "WTRG": "water_grid",
    "PNR": "water_grid", "WMS": "water_grid", "VLTO": "water_grid", "ECL": "water_grid",
    "ETN": "water_grid", "PWR": "water_grid", "HUBB": "water_grid", "AYI": "water_grid",
    "TT": "water_grid", "DE": "sustainable_agriculture", "CTVA": "sustainable_agriculture",
    "AGCO": "sustainable_agriculture",
}
CORE_STOCKS = ["MSFT", "CSCO", "TXN", "ADP", "ACN", "IBM", "JNJ", "ABT", "MDT", "PG", "KO",
               "PEP", "CL", "KMB", "GIS", "HSY", "HD", "LOW", "COST", "TGT", "NKE", "MCD",
               "SBUX", "LIN", "APD", "SHW", "UNP", "MMC", "AON", "TRV", "CB", "BLK",
               "AEP", "XEL", "ED", "WEC", "DTE", "ES", "MRK", "AMGN"]

# ---------------- Configuration overrides ----------------
# The Configuration workspace writes user-edited parameters to data/config_overrides.json.
# They are applied here at import so the CLI, the API and the monitor all see the same
# values. Keys are the interface's flat setting keys (see settings.py for metadata).
OVERRIDES_PATH = DATA_DIR / "config_overrides.json"


def _apply_overrides():
    import json
    if not OVERRIDES_PATH.exists():
        return
    try:
        ov = json.loads(OVERRIDES_PATH.read_text(encoding="utf-8"))
    except Exception as e:  # corrupted file: keep shipped defaults, report in server log
        print(f"config_overrides.json ignored ({e})")
        return
    g = globals()
    scalars = ["CAPITAL", "START_DATE", "END_DATE", "HORIZON_DAYS", "DRIFT_BAND", "OPT_TOL",
               "BETA_LO", "BETA_HI", "BETA_TARGET", "MIN_N", "MAX_N", "MIN_W", "RF", "ERP",
               "DEF_PREMIUM", "W_CAPM", "MOM_TILT", "PRICE_HISTORY", "EST_WINDOW", "CACHE_HOURS",
               "INFO_SLEEP", "MAX_FUNDAMENTAL_FETCH", "MIN_COVERAGE", "MAX_KURT", "MIN_ROE_CORE",
               "MAX_DE", "MIN_YIELD_CORE", "MAX_PAYOUT", "STABILITY_DRAWS", "STABILITY_NOISE",
               "MC_PATHS", "T_DOF", "SEED", "CVAR_ALPHA", "PT_LAMBDA", "GARCH_SPIKE",
               "EWMA_LAMBDA", "SMA_DAYS", "STRICT_PLATFORM"]
    for k in scalars:
        if k in ov:
            g[k] = ov[k]
    for key, (d, k) in {"SLEEVE_DEF": ("SLEEVE_TARGET", "defensive"), "SLEEVE_CORE": ("SLEEVE_TARGET", "core"),
                        "SLEEVE_THEME": ("SLEEVE_TARGET", "thematic")}.items():
        if key in ov:
            g[d][k] = float(ov[key])
    maxw = {"MAX_W_DEF": ("defensive", "etf"), "MAX_W_CORE_ETF": ("core", "etf"),
            "MAX_W_CORE_STK": ("core", "stock"), "MAX_W_THEME_ETF": ("thematic", "etf"),
            "MAX_W_THEME_STK": ("thematic", "stock")}
    for key, kk in maxw.items():
        if key in ov:
            MAX_W[kk] = float(ov[key])
    volcap = {"VOL_CAP_DEF": ("defensive", "etf"), "VOL_CAP_CORE_ETF": ("core", "etf"),
              "VOL_CAP_CORE_STK": ("core", "stock"), "VOL_CAP_THEME_ETF": ("thematic", "etf"),
              "VOL_CAP_THEME_STK": ("thematic", "stock")}
    for key, kk in volcap.items():
        if key in ov:
            VOL_CAP[kk] = float(ov[key])
    short = {"SHORTLIST_DEF": ("defensive", "etf"), "SHORTLIST_CORE_ETF": ("core", "etf"),
             "SHORTLIST_CORE_STK": ("core", "stock"), "SHORTLIST_THEME_ETF": ("thematic", "etf"),
             "SHORTLIST_THEME_STK": ("thematic", "stock")}
    for key, kk in short.items():
        if key in ov:
            SHORTLIST_K[kk] = int(ov[key])
    for key, s in {"DEDUP_DEF": "defensive", "DEDUP_CORE": "core", "DEDUP_THEME": "thematic"}.items():
        if key in ov:
            DEDUP_RHO[s] = float(ov[key])
    if "MIN_ADV_STK" in ov:
        MIN_ADV["stock"] = float(ov["MIN_ADV_STK"])
    if "MIN_ADV_ETF" in ov:
        MIN_ADV["etf"] = float(ov["MIN_ADV_ETF"])
    if "BLOCKED" in ov:
        items = ov["BLOCKED"]
        if isinstance(items, str):
            items = [x.strip().upper() for x in items.split(",") if x.strip()]
        g["BLOCKED"] = set(items)


_apply_overrides()