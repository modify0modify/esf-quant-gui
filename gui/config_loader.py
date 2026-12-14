
"""Config loader: read/write config module attributes, run pipeline, capture stdout."""

import sys
import io
import threading
from pathlib import Path
from typing import Any, Callable, Optional

# We import the original config module lazily so the GUI can import this file without
# triggering yfinance imports at startup.
_CONFIG = None

def _get_config():
    global _CONFIG
    if _CONFIG is None:
        import config as C
        _CONFIG = C
    return _CONFIG

# ---------------------------------------------------------------------------
# Schema: maps config attributes to their types and display metadata.
# Each entry: attribute_name -> (type_fn, category, display_name, tooltip)
# type_fn is used for validation / type coercion.
# ---------------------------------------------------------------------------
SCHEMA = {
    # Mandate
    "CAPITAL": (float, "mandate", "Starting Capital", "Starting portfolio value. Update to current portfolio value during mid-window recalibration."),
    "START_DATE": (str, "mandate", "Start Date", "Competition window start (YYYY-MM-DD)."),
    "END_DATE": (str, "mandate", "End Date", "Competition window end (YYYY-MM-DD). Must be after START_DATE."),
    "HORIZON_DAYS": (int, "mandate", "Horizon (Trading Days)", "Trading days remaining for risk simulation."),
    "TRADING_DAYS": (int, "mandate", "Annual Trading Days", "Fixed at 252. Should not normally be changed."),
    "SLEEVE_TARGET": (dict, "mandate", "Sleeve Targets", "Sleeve allocation targets (must sum to 1.0)."),
    "DRIFT_BAND": (float, "mandate", "Drift Band", "±%% sleeve drift before rebalancing trigger. Smaller = more trading."),
    "OPT_TOL": (float, "mandate", "Optimizer Tolerance", "Optimizer lands within ±%% of targets. Must be < DRIFT_BAND."),
    "BETA_LO": (float, "mandate", "Beta Lower Bound", "Lower beta bound. Must be < BETA_TARGET."),
    "BETA_HI": (float, "mandate", "Beta Upper Bound", "Upper beta bound. Must be > BETA_TARGET."),
    "BETA_TARGET": (float, "mandate", "Beta Target", "Target portfolio beta. Keep LO < TARGET < HI."),

    # Position Rules
    "MIN_N": (int, "position_rules", "Minimum Holdings", "Minimum number of holdings. Raising forces more diversification."),
    "MAX_N": (int, "position_rules", "Maximum Holdings", "Maximum number of holdings."),
    "MIN_W": (float, "position_rules", "Minimum Weight", "Minimum position weight (as decimal, e.g. 0.02 = 2%%)."),
    "MAX_W": (dict, "position_rules", "Max Weight Caps", "Maximum position weight per (sleeve, type)."),
    "RIDGE_SCHEDULE": (list, "position_rules", "Ridge Schedule", "Diversification penalty schedule. Leave as-is unless you understand the implications."),

    # Return Assumptions
    "RF": (float, "return_assumptions", "Risk-Free Rate", "Current 3-month T-bill yield (decimal). Update from treasury.gov."),
    "ERP": (float, "return_assumptions", "Equity Risk Premium", "Usual range 0.04-0.06. Don't move more than ±0.01 at a time."),
    "DEF_PREMIUM": (float, "return_assumptions", "Defensive Premium", "Extra return assumed for defensive bonds (0-0.01)."),
    "W_CAPM": (float, "return_assumptions", "CAPM Weight", "Weight on CAPM vs historical mean. 0-1. Higher = smoother."),
    "MOM_TILT": (float, "return_assumptions", "Momentum Tilt", "Return tilt per unit of momentum. Set to 0 to disable."),

    # Data
    "PRICE_HISTORY": (str, "data", "Price History Period", "Download length, e.g. \"3y\", \"1y\", \"5y\"."),
    "EST_WINDOW": (int, "data", "Estimation Window (Days)", "Trading days used for covariance and beta (~2y = 504)."),
    "CACHE_HOURS": (int, "data", "Cache TTL (Hours)", "Price data cache TTL. Raise to avoid re-downloading."),
    "INFO_TTL_DAYS": (int, "data", "Info Cache TTL (Days)", "Fundamentals cache TTL."),
    "INFO_SLEEP": (float, "data", "Info Fetch Delay (Sec)", "Delay between fundamental data fetches. Raise to 1.0 if rate-limited."),
    "MAX_FUNDAMENTAL_FETCH": (int, "data", "Max Fundamentals Fetch", "Max tickers per fundamentals batch. Lower to 80 if rate-limited."),
    "MIN_COVERAGE": (float, "data", "Min Data Coverage", "Minimum data coverage fraction (0-1). Lower slightly only if good tickers dropped."),

    # Gates
    "MIN_ADV": (dict, "gates", "Min ADV", "Minimum median daily dollar volume: stock=$25M, etf=$1M."),
    "VOL_CAP": (dict, "gates", "Volatility Caps", "Maximum annual volatility per (sleeve, type). Loosen by +0.02 increments."),
    "MAX_KURT": (float, "gates", "Max Excess Kurtosis", "Maximum excess kurtosis (stocks only)."),
    "MIN_ROE_CORE": (float, "gates", "Min ROE (Core Stocks)", "Core stock minimum ROE. Loosen by -0.01 to -0.02."),
    "MAX_DE": (float, "gates", "Max Debt/Equity", "Core stock max debt-to-equity. Loosen by +0.25 increments."),
    "MIN_YIELD_CORE": (float, "gates", "Min Yield (Core Stocks)", "Core stock minimum dividend yield."),
    "MAX_PAYOUT": (float, "gates", "Max Payout Ratio", "Core stock max dividend payout ratio."),
    "EXCLUDE_KEYWORDS": (list, "gates", "Excluded Industry Keywords", "Industry exclusions (ethical mandate). Never remove items unless rules changed."),
    "BLACKLIST": (set, "gates", "Ticker Blacklist", "Ticker exclusions. Add platform-rejected tickers here."),

    # Selection
    "SHORTLIST_K": (dict, "selection", "Shortlist Size", "Candidates reaching optimizer per (sleeve, kind)."),
    "DEDUP_RHO": (dict, "selection", "Dedup Correlation", "Correlation threshold for deduplication per sleeve."),
    "SCORE_WEIGHTS": (dict, "selection", "Score Weights", "Factor weights in ranking per sleeve."),
    "STABILITY_DRAWS": (int, "selection", "Stability Draws", "Robustness test iterations."),
    "STABILITY_NOISE": (float, "selection", "Stability Noise", "Noise level for stability test (0-1)."),

    # Risk Model
    "MC_PATHS": (int, "risk", "Monte Carlo Paths", "Simulation paths. Lower to 5000 for faster test runs."),
    "T_DOF": (int, "risk", "Student-t DOF", "Fat-tail parameter. Lower = fatter tails, more conservative."),
    "SEED": (int, "risk", "Random Seed", "Keep fixed for reproducibility."),
    "CVAR_ALPHA": (float, "risk", "CVaR Confidence", "CVaR confidence level (0.90-0.99)."),
    "RUIN_FLOORS": (list, "risk", "Ruin Floors", "Loss levels in ruin table (list of floats)."),

    # Monitor
    "GARCH_SPIKE": (float, "monitor", "GARCH Spike Threshold", "Volatility alarm multiplier. Lower = more alarms."),
    "EWMA_LAMBDA": (float, "monitor", "EWMA Lambda", "EWMA decay factor (0.90-0.99). Standard RiskMetrics value."),
    "SMA_DAYS": (int, "monitor", "SMA Days", "Simple moving average days for trend line."),

    # Platform
    "PLATFORM_CONFIRMED": (set, "platform", "Platform-Confirmed ETFs", "ETFs confirmed tradable on the simulator."),
    "STRICT_PLATFORM": (bool, "platform", "Strict Platform Mode", "True = use ONLY confirmed ETFs."),
    "BLOCKED": (set, "platform", "Blocked Tickers", "Tickers the simulator rejected."),
}

CATEGORIES = [
    ("mandate", "Mandate"),
    ("position_rules", "Position Rules"),
    ("return_assumptions", "Return Assumptions"),
    ("data", "Data"),
    ("gates", "Gates"),
    ("selection", "Selection"),
    ("risk", "Risk Model"),
    ("monitor", "Monitor"),
    ("platform", "Platform"),
]


def get_all_config() -> dict:
    """Return a dict of all config attribute -> current value."""
    C = _get_config()
    return {attr: getattr(C, attr, None) for attr in SCHEMA}


def get_config_value(attr: str) -> Any:
    """Get a single config attribute value."""
    return getattr(_get_config(), attr, None)


def apply_config(changes: dict) -> list[str]:
    """Apply changes to the config module in-memory.
    Returns a list of error messages. Empty list = success.
    """
    C = _get_config()
    errors = []
    for attr, value in changes.items():
        if attr not in SCHEMA:
            errors.append(f"Unknown attribute: {attr}")
            continue
        try:
            setattr(C, attr, value)
        except Exception as e:
            errors.append(f"{attr}: {e}")
    return errors


def validate_config(changes: dict) -> list[str]:
    """Validate proposed changes without applying them.
    Returns a list of validation error messages.
    """
    errors = []
    C = _get_config()
    for attr, value in changes.items():
        if attr not in SCHEMA:
            errors.append(f"Unknown attribute: {attr}")
            continue
        typ, cat, name, _ = SCHEMA[attr]

        # Type check — accept int for float fields
        if typ == float and isinstance(value, (int, float)):
            pass
        elif not isinstance(value, typ):
            errors.append(f"{name}: expected {typ.__name__}, got {type(value).__name__}")

        # Range checks
        if attr == "CAPITAL" and isinstance(value, (int, float)) and value <= 0:
            errors.append(f"{name}: must be > 0")
        elif attr == "HORIZON_DAYS" and isinstance(value, int) and not (1 <= value <= 252):
            errors.append(f"{name}: must be between 1 and 252")
        elif attr == "MIN_N" and isinstance(value, int) and value <= 0:
            errors.append(f"{name}: must be >= 1")
        elif attr == "MAX_N" and isinstance(value, int) and value <= 0:
            errors.append(f"{name}: must be >= 1")
        elif attr == "MIN_W" and isinstance(value, (int, float)) and not (0 < value < 1):
            errors.append(f"{name}: must be between 0 and 1")
        elif attr == "DRIFT_BAND" and isinstance(value, (int, float)) and value <= 0:
            errors.append(f"{name}: must be > 0")
        elif attr == "OPT_TOL" and isinstance(value, (int, float)) and value <= 0:
            errors.append(f"{name}: must be > 0")
        elif attr == "RF" and isinstance(value, (int, float)) and value <= 0:
            errors.append(f"{name}: must be > 0")
        elif attr == "ERP" and isinstance(value, (int, float)) and not (0 <= value <= 0.20):
            errors.append(f"{name}: reasonable range is 0-0.20")
        elif attr == "W_CAPM" and isinstance(value, (int, float)) and not (0 <= value <= 1):
            errors.append(f"{name}: must be between 0 and 1")
        elif attr == "MC_PATHS" and isinstance(value, int) and not (1000 <= value <= 100000):
            errors.append(f"{name}: must be between 1000 and 100000")
        elif attr == "T_DOF" and isinstance(value, int) and value < 2:
            errors.append(f"{name}: must be >= 2")
        elif attr == "CVAR_ALPHA" and isinstance(value, (int, float)) and not (0.90 <= value <= 0.99):
            errors.append(f"{name}: must be between 0.90 and 0.99")
        elif attr == "GARCH_SPIKE" and isinstance(value, (int, float)) and value <= 1:
            errors.append(f"{name}: must be > 1")
        elif attr == "EWMA_LAMBDA" and isinstance(value, (int, float)) and not (0.90 <= value <= 0.99):
            errors.append(f"{name}: must be between 0.90 and 0.99")
        elif attr == "SMA_DAYS" and isinstance(value, int) and value <= 0:
            errors.append(f"{name}: must be > 0")
        elif attr == "MIN_COVERAGE" and isinstance(value, (int, float)) and not (0 <= value <= 1):
            errors.append(f"{name}: must be between 0 and 1")
        elif attr == "STABILITY_NOISE" and isinstance(value, (int, float)) and not (0 <= value <= 1):
            errors.append(f"{name}: must be between 0 and 1")

        # Cross-field validations
        if attr == "MIN_N" and isinstance(value, int):
            max_n = changes.get("MAX_N", getattr(C, "MAX_N", 18))
            if isinstance(max_n, int) and value > max_n:
                errors.append(f"{name}: must be <= MAX_N ({max_n})")
        if attr == "MAX_N" and isinstance(value, int):
            min_n = changes.get("MIN_N", getattr(C, "MIN_N", 12))
            if isinstance(min_n, int) and value < min_n:
                errors.append(f"{name}: must be >= MIN_N ({min_n})")
        if attr == "BETA_LO" and isinstance(value, (int, float)):
            target = changes.get("BETA_TARGET", getattr(C, "BETA_TARGET", 0.57))
            if isinstance(target, (int, float)) and value >= target:
                errors.append(f"{name}: must be < BETA_TARGET ({target})")
        if attr == "BETA_HI" and isinstance(value, (int, float)):
            target = changes.get("BETA_TARGET", getattr(C, "BETA_TARGET", 0.57))
            if isinstance(target, (int, float)) and value <= target:
                errors.append(f"{name}: must be > BETA_TARGET ({target})")
        if attr == "BETA_TARGET" and isinstance(value, (int, float)):
            lo = changes.get("BETA_LO", getattr(C, "BETA_LO", 0.50))
            hi = changes.get("BETA_HI", getattr(C, "BETA_HI", 0.65))
            if isinstance(lo, (int, float)) and value <= lo:
                errors.append(f"{name}: must be > BETA_LO ({lo})")
            if isinstance(hi, (int, float)) and value >= hi:
                errors.append(f"{name}: must be < BETA_HI ({hi})")
        if attr == "SLEEVE_TARGET" and isinstance(value, dict):
            total = sum(value.values())
            if abs(total - 1.0) > 0.001:
                errors.append(f"{name}: must sum to 1.0 (currently {total:.3f})")
        if attr == "OPT_TOL" and isinstance(value, (int, float)):
            drift = changes.get("DRIFT_BAND", getattr(C, "DRIFT_BAND", 0.03))
            if isinstance(drift, (int, float)) and value >= drift:
                errors.append(f"{name}: must be < DRIFT_BAND ({drift})")

    return errors


# ---------------------------------------------------------------------------
# Pipeline runner (QThread-compatible)
# ---------------------------------------------------------------------------
class PipelineResult:
    """Captures the result of a pipeline run."""
    def __init__(self, success: bool, message: str, outputs: Optional[dict] = None):
        self.success = success
        self.message = message
        self.outputs = outputs or {}


class PipelineRunner(threading.Thread):
    """Run the pipeline in a background thread with stdout capture."""

    def __init__(self, on_output: Callable[[str], None], on_done: Callable[[PipelineResult], None],
                 refresh: bool = False, no_charts: bool = False):
        super().__init__(daemon=True)
        self.on_output = on_output
        self.on_done = on_done
        self.refresh = refresh
        self.no_charts = no_charts

    def run(self):
        buf = io.StringIO()
        old_stdout = sys.stdout
        sys.stdout = buf
        try:
            import run_all
            # Override CLI args by modifying sys.argv
            import argparse
            # Simulate argparse behavior
            sys.argv = ["run_all.py"]
            if self.refresh:
                sys.argv.append("--refresh")
            if self.no_charts:
                sys.argv.append("--no-charts")
            run_all.main()
            success = True
            message = "Pipeline completed successfully."
            # Read outputs
            from pathlib import Path
            import config as C
            outputs = {}
            out_dir = C.OUT_DIR
            for f in out_dir.glob("*.csv"):
                try:
                    import pandas as pd
                    outputs[f.stem] = pd.read_csv(f)
                except:
                    outputs[f.stem] = f.name
            result = PipelineResult(success, message, outputs)
        except Exception as e:
            import traceback
            result = PipelineResult(False, f"Pipeline failed: {e}\n{traceback.format_exc()}")
        finally:
            sys.stdout = old_stdout
            captured = buf.getvalue()
            self.on_output(captured)
            self.on_done(result)
