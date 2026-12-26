"""Configuration metadata, current values, validation and persistence.

The Configuration workspace edits the parameters declared in config.py. Values are
read live from the config module (which already has any saved overrides applied),
validated here, and saved to data/config_overrides.json with an append-only change
log in data/config_log.json.
"""
import datetime as dt
import importlib
import json
import shutil

import config as C

LOG_PATH = C.DATA_DIR / "config_log.json"
BACKUP_DIR = C.DATA_DIR / "backups"

# (group, key, label, type, unit, help, config attribute)
# pct values are decimals in config.py and in the API; the interface displays them as %.
SETTINGS = [
    ("mandate", "CAPITAL", "Capital", "money", "USD", "Starting money for the competition window.", "CAPITAL"),
    ("mandate", "START_DATE", "Start date", "date", None, None, "START_DATE"),
    ("mandate", "END_DATE", "End date", "date", None, None, "END_DATE"),
    ("mandate", "HORIZON_DAYS", "Horizon", "int", "trading days", "Trading days simulated by the risk engine.", "HORIZON_DAYS"),
    ("mandate", "SLEEVE_DEF", "Defensive target", "pct", None, None, ("SLEEVE_TARGET", "defensive")),
    ("mandate", "SLEEVE_CORE", "Core target", "pct", None, None, ("SLEEVE_TARGET", "core")),
    ("mandate", "SLEEVE_THEME", "Thematic target", "pct", None, None, ("SLEEVE_TARGET", "thematic")),
    ("mandate", "DRIFT_BAND", "Drift band", "pct", "±", "Sleeve drift that triggers rebalancing.", "DRIFT_BAND"),
    ("mandate", "OPT_TOL", "Optimiser tolerance", "pct", "±", "How far the optimiser may land from a sleeve target.", "OPT_TOL"),
    ("mandate", "BETA_LO", "Beta floor", "dec", None, None, "BETA_LO"),
    ("mandate", "BETA_HI", "Beta ceiling", "dec", None, None, "BETA_HI"),
    ("mandate", "BETA_TARGET", "Beta target", "dec", None, None, "BETA_TARGET"),

    ("positions", "MIN_N", "Minimum holdings", "int", None, None, "MIN_N"),
    ("positions", "MAX_N", "Maximum holdings", "int", None, None, "MAX_N"),
    ("positions", "MIN_W", "Minimum weight", "pct", None, None, "MIN_W"),
    ("positions", "MAX_W_DEF", "Defensive ETF cap", "pct", None, None, ("MAX_W", ("defensive", "etf"))),
    ("positions", "MAX_W_CORE_ETF", "Core ETF cap", "pct", None, None, ("MAX_W", ("core", "etf"))),
    ("positions", "MAX_W_CORE_STK", "Core stock cap", "pct", None, None, ("MAX_W", ("core", "stock"))),
    ("positions", "MAX_W_THEME_ETF", "Thematic ETF cap", "pct", None, None, ("MAX_W", ("thematic", "etf"))),
    ("positions", "MAX_W_THEME_STK", "Thematic stock cap", "pct", None, None, ("MAX_W", ("thematic", "stock"))),

    ("returns", "RF", "Risk-free rate", "pct", None, "Current 3-month T-bill yield, as a decimal.", "RF"),
    ("returns", "ERP", "Equity risk premium", "pct", None, "Usual range 4–6%. Move in steps of no more than ±1%.", "ERP"),
    ("returns", "DEF_PREMIUM", "Defensive premium", "pct", None, None, "DEF_PREMIUM"),
    ("returns", "W_CAPM", "CAPM weight", "dec", None, "Weight on CAPM against the shrunk historical mean.", "W_CAPM"),
    ("returns", "MOM_TILT", "Momentum tilt", "pct", None, "Return tilt per z-score of 12–1 month momentum. Zero disables momentum.", "MOM_TILT"),

    ("data", "PRICE_HISTORY", "Price history", "text", None, None, "PRICE_HISTORY"),
    ("data", "EST_WINDOW", "Estimation window", "int", "days", None, "EST_WINDOW"),
    ("data", "CACHE_HOURS", "Cache lifetime", "int", "hours", None, "CACHE_HOURS"),
    ("data", "INFO_SLEEP", "Fundamentals sleep", "dec", "s", None, "INFO_SLEEP"),
    ("data", "MAX_FUNDAMENTAL_FETCH", "Max fundamental fetches", "int", None, None, "MAX_FUNDAMENTAL_FETCH"),
    ("data", "MIN_COVERAGE", "Minimum coverage", "pct", None, None, "MIN_COVERAGE"),

    ("gates", "MIN_ADV_STK", "Min ADV — stock", "money", None, None, ("MIN_ADV", "stock")),
    ("gates", "MIN_ADV_ETF", "Min ADV — ETF", "money", None, None, ("MIN_ADV", "etf")),
    ("gates", "VOL_CAP_DEF", "Vol cap — defensive", "pct", None, None, ("VOL_CAP", ("defensive", "etf"))),
    ("gates", "VOL_CAP_CORE_ETF", "Vol cap — core ETF", "pct", None, None, ("VOL_CAP", ("core", "etf"))),
    ("gates", "VOL_CAP_CORE_STK", "Vol cap — core stock", "pct", None, None, ("VOL_CAP", ("core", "stock"))),
    ("gates", "VOL_CAP_THEME_ETF", "Vol cap — thematic ETF", "pct", None, None, ("VOL_CAP", ("thematic", "etf"))),
    ("gates", "VOL_CAP_THEME_STK", "Vol cap — thematic stock", "pct", None, None, ("VOL_CAP", ("thematic", "stock"))),
    ("gates", "MAX_KURT", "Max excess kurtosis", "dec", None, None, "MAX_KURT"),
    ("gates", "MIN_ROE_CORE", "Min ROE — core", "pct", None, None, "MIN_ROE_CORE"),
    ("gates", "MAX_DE", "Max debt / equity", "dec", None, None, "MAX_DE"),
    ("gates", "MIN_YIELD_CORE", "Min dividend yield", "pct", None, None, "MIN_YIELD_CORE"),
    ("gates", "MAX_PAYOUT", "Max payout ratio", "pct", None, None, "MAX_PAYOUT"),

    ("selection", "SHORTLIST_DEF", "Shortlist — defensive", "int", None, None, ("SHORTLIST_K", ("defensive", "etf"))),
    ("selection", "SHORTLIST_CORE_ETF", "Shortlist — core ETF", "int", None, None, ("SHORTLIST_K", ("core", "etf"))),
    ("selection", "SHORTLIST_CORE_STK", "Shortlist — core stock", "int", None, None, ("SHORTLIST_K", ("core", "stock"))),
    ("selection", "SHORTLIST_THEME_ETF", "Shortlist — thematic ETF", "int", None, None, ("SHORTLIST_K", ("thematic", "etf"))),
    ("selection", "SHORTLIST_THEME_STK", "Shortlist — thematic stock", "int", None, None, ("SHORTLIST_K", ("thematic", "stock"))),
    ("selection", "DEDUP_DEF", "De-dup ρ — defensive", "dec", None, None, ("DEDUP_RHO", "defensive")),
    ("selection", "DEDUP_CORE", "De-dup ρ — core", "dec", None, None, ("DEDUP_RHO", "core")),
    ("selection", "DEDUP_THEME", "De-dup ρ — thematic", "dec", None, None, ("DEDUP_RHO", "thematic")),
    ("selection", "STABILITY_DRAWS", "Stability draws", "int", None, None, "STABILITY_DRAWS"),
    ("selection", "STABILITY_NOISE", "Stability noise", "pct", None, None, "STABILITY_NOISE"),

    ("risk", "MC_PATHS", "Monte Carlo paths", "int", None, None, "MC_PATHS"),
    ("risk", "T_DOF", "Student-t degrees of freedom", "int", None, "Lower means fatter tails and more conservative risk numbers.", "T_DOF"),
    ("risk", "SEED", "Seed", "int", None, "Keep fixed for reproducibility.", "SEED"),
    ("risk", "CVAR_ALPHA", "CVaR confidence", "pct", None, None, "CVAR_ALPHA"),
    ("risk", "PT_LAMBDA", "Loss aversion λ", "dec", None, None, "PT_LAMBDA"),

    ("monitor", "GARCH_SPIKE", "Volatility alarm", "dec", "× realised", "Forecast-to-realised ratio that raises an alarm.", "GARCH_SPIKE"),
    ("monitor", "EWMA_LAMBDA", "EWMA λ", "dec", None, None, "EWMA_LAMBDA"),
    ("monitor", "SMA_DAYS", "Trend line", "int", "days", None, "SMA_DAYS"),

    ("platform", "STRICT_PLATFORM", "Strict simulator platform", "bool", None,
     "Restrict the universe to ETFs confirmed tradable on the simulator.", "STRICT_PLATFORM"),
    ("platform", "BLOCKED", "Blocked tickers", "text", None,
     "Comma separated. Tickers the simulator rejected; add and rerun.", "BLOCKED"),
]

GROUP_ORDER = ["mandate", "positions", "returns", "data", "gates", "selection", "risk", "monitor", "platform"]


def _get(attr):
    if isinstance(attr, tuple):
        name, key = attr
        node = getattr(C, name)
        if isinstance(key, tuple):
            return node[key]
        return node[key]
    return getattr(C, attr)


def _set_override(ov, key, value):
    ov[key] = value


def current_values():
    out = {}
    for g, key, _l, _t, _u, _h, attr in SETTINGS:
        v = _get(attr)
        if key == "BLOCKED":
            v = ",".join(sorted(v)) if isinstance(v, (set, list, tuple)) else (v or "")
        out[key] = v
    return out


def groups():
    vals = current_values()
    out = {}
    for g in GROUP_ORDER:
        items = []
        for gg, key, label, typ, unit, help_, attr in SETTINGS:
            if gg != g:
                continue
            item = {"key": key, "label": label, "type": typ, "value": vals[key], "group": g}
            if unit:
                item["unit"] = unit
            if help_:
                item["help"] = help_
            items.append(item)
        out[g] = items
    return out


def validate(vals):
    """vals: full dict of canonical values. Returns {key: message}."""
    e = {}
    try:
        sleeve = sum(float(vals[k]) for k in ("SLEEVE_DEF", "SLEEVE_CORE", "SLEEVE_THEME"))
        if abs(sleeve - 1.0) > 0.0001:
            for k in ("SLEEVE_DEF", "SLEEVE_CORE", "SLEEVE_THEME"):
                e[k] = f"Sleeve targets sum to {sleeve * 100:.1f}% — must be exactly 100%."
        min_n, max_n, min_w = float(vals["MIN_N"]), float(vals["MAX_N"]), float(vals["MIN_W"])
        if min_n * min_w > 1.0:
            e["MIN_W"] = f"MIN_N × MIN_W = {min_n * min_w * 100:.1f}% exceeds 100%."
        if max_n * min_w > 1.0:
            e["MAX_N"] = f"MAX_N × MIN_W = {max_n * min_w * 100:.1f}% exceeds 100%."
        if min_n > max_n:
            e["MIN_N"] = "Minimum holdings cannot exceed the maximum."
        lo, hi, t = float(vals["BETA_LO"]), float(vals["BETA_HI"]), float(vals["BETA_TARGET"])
        if not (lo < t < hi):
            e["BETA_TARGET"] = "Keep BETA_LO < BETA_TARGET < BETA_HI."
        if not (lo < hi):
            e["BETA_HI"] = "The ceiling must be above the floor."
        if float(vals["OPT_TOL"]) >= float(vals["DRIFT_BAND"]):
            e["OPT_TOL"] = "Keep the optimiser tolerance well below the drift band."
        if not (0 <= float(vals["RF"]) <= 0.2):
            e["RF"] = "Risk-free rate looks wrong — enter a percentage, not basis points."
        if float(vals["HORIZON_DAYS"]) > 60 or float(vals["HORIZON_DAYS"]) < 1:
            e["HORIZON_DAYS"] = "Horizon must be between 1 and 60 trading days."
        if int(vals["MC_PATHS"]) < 1000:
            e["MC_PATHS"] = "Use at least 1,000 Monte Carlo paths."
        if not (2 < int(vals["T_DOF"]) <= 30):
            e["T_DOF"] = "Degrees of freedom must be > 2 (variance exists) and ≤ 30."
        for k, v in vals.items():
            if isinstance(v, (int, float)) and v != v:
                e[k] = "Value is not a number."
    except (TypeError, ValueError, KeyError) as ex:
        e["_"] = f"Invalid configuration values: {ex}"
    return e


def load_overrides():
    if C.OVERRIDES_PATH.exists():
        try:
            return json.loads(C.OVERRIDES_PATH.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def load_log():
    if LOG_PATH.exists():
        try:
            return json.loads(LOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def save(changes):
    """Apply `changes` (canonical key -> value). Returns (ok, errors, settings)."""
    before = current_values()
    vals = dict(before)
    for k, v in changes.items():
        if k not in vals:
            raise ValueError(f"Unknown setting '{k}'")
        cur = vals[k]
        if isinstance(cur, bool) or isinstance(v, bool):
            vals[k] = bool(v)
        elif isinstance(cur, str) or isinstance(v, str):
            vals[k] = "" if v is None else str(v)
        elif isinstance(cur, int) and not isinstance(cur, bool):
            vals[k] = int(round(float(v)))
        else:
            vals[k] = float(v)
    if isinstance(vals.get("BLOCKED"), str):
        vals["BLOCKED"] = ",".join(sorted({x.strip().upper() for x in vals["BLOCKED"].split(",") if x.strip()}))
    errors = validate(vals)
    if errors:
        return False, errors, None
    ov = load_overrides()
    entries = []
    for k, v in vals.items():
        if k in changes or (k == "BLOCKED" and vals[k] != before[k]):
            if v == before[k]:
                continue
            ov[k] = v
            entries.append({"key": k, "from": before[k], "to": v})
    C.OVERRIDES_PATH.write_text(json.dumps(ov, indent=1), encoding="utf-8")
    log = load_log()
    for ent in entries:
        log.insert(0, {"date": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "who": "you",
                       "setting": ent["key"], "from": _fmt(ent["from"]), "to": _fmt(ent["to"]),
                       "reason": "Edited in the interface", "tests": "not run"})
    LOG_PATH.write_text(json.dumps(log[:200], indent=1), encoding="utf-8")
    reload_config()
    return True, {}, groups()


def _jsonable(v):
    if isinstance(v, (set, list, tuple)):
        return ",".join(sorted(v))
    return v


def _fmt(v):
    if isinstance(v, float):
        return f"{v:.4g}"
    return str(v)


def reload_config():
    importlib.reload(C)


def backup():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = BACKUP_DIR / f"config_{stamp}.py.bak"
    shutil.copyfile(C.ROOT / "config.py", dst)
    ov = C.OVERRIDES_PATH
    if ov.exists():
        shutil.copyfile(ov, BACKUP_DIR / f"config_overrides_{stamp}.json.bak")
    return dst.name
