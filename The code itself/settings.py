"""Configuration metadata, current values, validation and persistence.

The Configuration workspace edits the parameters declared in config.py. Values are
read live from the config module, validated here, and written back into config.py
itself (the single source of truth): the file's assignment statements for the
changed parameters are rewritten in place, everything else in the file is left
untouched. A timestamped backup of config.py is saved to data/backups/ before every
write, and each change is appended to data/config_log.json.
"""
import ast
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


def load_log():
    if LOG_PATH.exists():
        try:
            return json.loads(LOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


# ------------------------------------------------------------------ config.py patching
def _desired(vals):
    """Desired value for every config.py name controlled by SETTINGS (full mapping)."""
    out = {}
    for g, key, _l, _t, _u, _h, attr in SETTINGS:
        v = vals[key]
        if isinstance(attr, tuple):
            name, sub = attr
            node = out.get(name)
            if node is None:
                node = dict(getattr(C, name))
                out[name] = node
            if name == "SHORTLIST_K":
                node[sub] = int(v)
            else:
                node[sub] = float(v)
        elif attr == "BLOCKED":
            if isinstance(v, (set, list, tuple)):
                out[attr] = set(v)
            else:
                out[attr] = {x.strip().upper() for x in str(v).split(",") if x.strip()}
        else:
            out[attr] = v
    return out


def _literal(value):
    if isinstance(value, bool):
        return "True" if value else "False"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, set):
        if not value:
            return "set()"
        return "{" + ", ".join(repr(x) for x in sorted(value)) + "}"
    return repr(value)


def _dict_literal(d, prefix_len):
    """Multi-line dict literal with continuation lines aligned under the opening brace."""
    items = []
    for k, v in d.items():
        ks = "(" + ", ".join(repr(x) for x in k) + ")" if isinstance(k, tuple) else repr(k)
        items.append(f"{ks}: {_literal(v)}")
    pad = " " * (prefix_len + 1)
    lines = []
    for i, it in enumerate(items):
        lead = "{" if i == 0 else pad
        end = "," if i < len(items) - 1 else "}"
        lines.append(lead + it + end)
    return "\n".join(lines)


def _patch_config_py(desired, only):
    """Rewrite the assignment statements touched by the changed parameters in config.py.

    `desired` holds the full desired value for every controlled name; `only` is the set
    of config names that changed. Statements are replaced only when they assign one of
    those names (a dict is rewritten with its complete desired value). Comments, ordering
    and all unrelated code stay byte-for-byte identical.
    """
    path = C.ROOT / "config.py"
    with open(path, "r", encoding="utf-8", newline="") as f:
        text = f.read()
    lines = text.splitlines(keepends=True)
    tree = ast.parse(text)
    edits = []
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        names = []
        for t in node.targets:
            if isinstance(t, ast.Name):
                names.append(t.id)
            elif isinstance(t, ast.Tuple):
                names.extend(e.id for e in t.elts if isinstance(e, ast.Name))
        if not any(n in only for n in names):
            continue
        s, e = node.lineno - 1, node.end_lineno
        nl = "\r\n" if lines[s].endswith("\r\n") else ("\n" if lines[s].endswith("\n") else "")
        last_line = lines[e - 1].rstrip("\r\n")
        tail = last_line[node.end_col_offset:] if node.end_col_offset is not None else ""
        comment = ("  " + tail.strip()) if tail.strip().startswith("#") else ""
        if len(names) == 1:
            n = names[0]
            val = desired[n]
            if isinstance(val, dict):
                body = f"{n} = {_dict_literal(val, len(n) + 3)}"
            else:
                body = f"{n} = {_literal(val)}"
        else:
            vals = [_literal(desired[n] if n in desired else getattr(C, n)) for n in names]
            body = f"{', '.join(names)} = {', '.join(vals)}"
        repl = body.replace("\n", nl) + comment + nl
        edits.append((s, e, repl))
    if not edits:
        return False
    for s, e, repl in sorted(edits, key=lambda x: -x[0]):
        lines[s:e] = [repl]
    new_text = "".join(lines)
    try:
        compile(new_text, str(path), "exec")
    except SyntaxError as ex:  # never write a broken config
        raise RuntimeError(f"Refusing to write config.py: patched file does not compile ({ex})")
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(new_text)
    return True


def save(changes):
    """Apply `changes` (canonical key -> value). Returns (ok, errors, settings, info)."""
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
        return False, errors, None, None
    changed = [k for k in vals if (k in changes or k == "BLOCKED") and vals[k] != before[k]]
    info = {"changed": changed, "backup": None}
    if changed:
        info["backup"] = backup()
        only = set()
        for g, key, _l, _t, _u, _h, attr in SETTINGS:
            if key in changed:
                only.add(attr[0] if isinstance(attr, tuple) else attr)
        _patch_config_py(_desired(vals), only)
        legacy = C.DATA_DIR / "config_overrides.json"
        if legacy.exists():  # superseded by direct writes into config.py
            legacy.unlink()
        reload_config()
        log = load_log()
        for k in changed:
            log.insert(0, {"date": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "who": "you",
                           "setting": k, "from": _fmt(before[k]), "to": _fmt(vals[k]),
                           "reason": "Edited in the interface (written to config.py)", "tests": "not run"})
        LOG_PATH.write_text(json.dumps(log[:200], indent=1), encoding="utf-8")
    return True, {}, groups(), info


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
    return dst.name
