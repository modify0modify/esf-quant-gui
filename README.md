# ESF Quant

**Quantitative Portfolio Research, Optimisation and Risk Management — engine and browser interface**

**Status:** Operational locally (backend API + React interface) | **Frontend version:** 0.1.0

---

## Project Overview

ESF Quant is a quantitative investment research application built around an ESG-aware, three-sleeve mandate
(defensive bonds, core equity, thematic equity). It screens a curated universe of US-listed ETFs and stocks against
hard liquidity/quality/mission gates, scores and de-duplicates the survivors, estimates expected returns and a shrunk
covariance matrix, optimises a constrained portfolio, produces proposed trade tickets, and evaluates risk with a
correlated Student-t Monte Carlo simulation and closed-form ruin bounds. A daily monitor re-prices an actual or planned
book and flags drift, beta and volatility anomalies.

The repository has two cooperating parts:

- **`The code itself/`** — the original Python quantitative engine (`run_all.py` and its modules). All financial
  calculations live here and are unchanged in methodology.
- **`esf-quant-ui/`** — a React/TypeScript single-page interface (Vite). Its visual design is final; every value it
  displays is now served from the backend API rather than a bundled dataset.
- **`The code itself/server.py`** — a small FastAPI server that runs the engine as a background job, persists a JSON
  snapshot of the latest results, and exposes them (plus monitor refresh, configuration and holdings persistence) to
  the interface.

<<<<<<< Updated upstream
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Run the GUI](#run-the-gui)
- [Run the quantitative engine](#run-the-quantitative-engine)
- [How the pipeline works](#how-the-pipeline-works)
- [Interface sections](#interface-sections)
- [Configuration](#configuration)
- [Generated outputs](#generated-outputs)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)
=======
The interface is a local-first tool: the API listens on `127.0.0.1:8000`, the Vite dev server on `localhost:5180`
and proxies `/api` to the backend. Nothing is routed to a broker; trade tickets are proposals only.

---
>>>>>>> Stashed changes

## Features

### Fully implemented and verified

- Genuine market data: daily split/dividend-adjusted prices and volumes from Yahoo Finance (`yfinance`), 3-year history.
- Genuine fundamentals: Yahoo Finance quote-summary fields when available, with **SEC EDGAR XBRL companyfacts** as an
  automatic fallback (revenue, net income, equity, liabilities/assets, DPS, EPS, shares outstanding → ROE, margin,
  D/E, payout, revenue growth, market cap). Trailing 12-month distribution yield from Yahoo dividend events.
- Universe construction, hard gates, sleeve scoring, correlation de-duplication, stability test (200 perturbed draws).
- Ledoit-Wolf shrunk covariance (correlation shrinkage with sample variances preserved), CAPM-blended expected returns
  with momentum tilt, betas versus SPY.
- Constrained SLSQP optimisation for `max_g`, `min_var`, `max_sharpe` with sleeve bands, beta band, per-(sleeve,kind)
  caps, minimum weight and name-count pruning; efficient frontier; leave-one-out contributions.
- Share rounding, trade tickets with limit prices, checks (earnings inside window, simulator confirmation), trade log,
  holdings template, selection cards, multi-sheet Excel workbook.
- Risk: 20,000-path multivariate Student-t Monte Carlo, GBM closed-form baseline, historical VaR/CVaR, excess
  kurtosis, ruin/floor-breach table (infinite-horizon bound, finite-horizon first-passage formula, Monte Carlo),
  prospect-theory diagnostic.
- Daily monitor: re-prices holdings (`data/holdings.csv`, or the latest planned tickets if the file is empty),
  GARCH(1,1)-t one-day-ahead volatility (EWMA fallback), spike ratio, 200-day SMA status, drift/beta/trim alerts.
- Backend API (FastAPI) with background pipeline job, real stage status and log streaming by polling, snapshot
  persistence, monitor refresh, configuration validation/persistence/backup, holdings persistence, security search
  and single-ticker validation.
- Interface workspaces (Overview, Pipeline, Universe & screen, Construction, Trade tickets, Risk & scenarios, Daily
  monitor, Configuration) all driven by live API responses: charts, tables, metrics, alerts, pipeline console,
  objective switching, monitor refresh, holdings editing, configuration save/backup.
- Honest error/empty states: backend-unreachable boot screen, first-run pipeline progress boot screen, failed-run
  status, monitor-unavailable panel, per-request error toasts.

### Partially implemented / requires configuration

- **Yahoo quote-summary fundamentals** depend on Yahoo's cookie/crumb endpoint being reachable from the host network.
  When it fails, the engine transparently uses SEC EDGAR. In SEC-fallback mode **ETF expense ratios and fund names**
  are not available (they come only from Yahoo or the curated universe list) and expense shows as `n/a`.
- **SEC EDGAR** requests use `SEC_USER_AGENT` (default is a placeholder value). Set it to your own app name and email.
- **Unit-test execution** from the interface is not automated; the Configuration page only notes the command to run.
- **Execution-state tracking for tickets** is session-local in the browser; no fill log is persisted server-side.

### Known unavailable

- Real-time / intraday quotes (provider feeds daily end-of-day bars only).
- Broker connectivity, order execution, live account data.
- Non-US exchanges, non-USD securities, short selling, transaction-cost modelling.
- Automatic ticker confirmation on the trading simulator (remains a manual `PLATFORM_CONFIRMED` step in `config.py`).

---

## Repository Structure

```text
esf-quant-gui/
├── .env.example                  Optional environment variables (SEC user agent, API host/port)
├── .gitignore
├── README.md
├── The code itself/              Quantitative engine + API backend (run from this directory)
│   ├── config.py                 All parameters and universe lists (single source of truth)
│   ├── data.py                   Universe build, price download (yfinance), fundamentals adapter
│   ├── fundamentals.py           Fundamentals layer: Yahoo info + SEC EDGAR XBRL fallback, caching
│   ├── screen.py                 Hard gates, sleeve scores, de-duplication, stability, gate report
│   ├── estimate.py               Returns, Ledoit-Wolf shrinkage, betas, expected returns
│   ├── optimize.py               SLSQP optimiser, frontier, leave-one-out, portfolio stats
│   ├── risk.py                   Student-t / GBM Monte Carlo, VaR/CVaR, ruin table
│   ├── theory.py                 Pure formula functions + method registry
│   ├── tickets.py                Share rounding, ticket table, cards, Excel writer
│   ├── monitor.py                Daily monitor (holdings re-pricing, GARCH, alerts) — CLI + `run()`
│   ├── plots.py                  Optional PNG charts (matplotlib)
│   ├── pipeline.py               Seven-stage orchestration shared by CLI and API
│   ├── run_all.py                CLI entry point (calls pipeline.execute)
│   ├── api_payload.py            Converts a pipeline result into the interface JSON payload
│   ├── settings.py               Configuration metadata, validation, config.py writer, change log, backup
│   ├── server.py                 FastAPI application (HTTP API on 127.0.0.1:8000)
│   ├── check_env.py              Dependency check
│   ├── requirements.txt
│   ├── tests/test_core.py        Unit tests (theory, risk model, shrinkage, optimiser constraints)
│   ├── data/
│   │   ├── holdings.csv          Editable book (ticker,shares; optional CASH row)
│   │   ├── cache/                Generated: prices.pkl, fundamentals.json, sec/, api_snapshot.json …
│   │   ├── backups/              Generated: timestamped copies of config.py before every GUI save
│   │   └── config_log.json       Generated: change log of settings edited from the interface
│   └── outputs/                  Generated: CSVs, workbook, charts, selection cards
└── esf-quant-ui/
    ├── index.html
    ├── package.json / package-lock.json
    ├── vite.config.ts            Port 5180, /api proxy to http://127.0.0.1:8000
    ├── playwright.config.ts
    ├── tsconfig.json
    ├── tools/build_demo_data.py  Regenerates the archived fixture from outputs (not used at runtime)
    ├── tests/
    │   ├── navigation.spec.ts    Playwright regression tests for all workspaces
    │   └── fixtures/demo.json    Archived demonstration dataset (fixture only — never loaded by the app)
    └── src/
        ├── main.tsx              Boot loader: waits for the backend / first pipeline run, shows errors honestly
        ├── App.tsx               Routing, pipeline run + polling, data reload, objective state
        ├── data/index.ts         API client (`api`, `loadData`) and mutable `D` payload binding
        ├── components/           Shell, charts, UI primitives, ErrorBoundary
        ├── pages/                One component per workspace
        ├── lib/format.ts         Number/date formatting
        ├── assets/fonts/         Fonts
        └── styles/app.css        Interface styling
```

Generated directories (`data/cache/`, `outputs/`, `node_modules/`, `dist/`) are ignored by Git.

---

## Technology Stack

| Layer | Technology |
|---|---|
| Engine language | Python 3.14 (verified). Uses `numpy`, `pandas`, `scipy`, `yfinance`, `arch`, `matplotlib`, `openpyxl`, `requests` |
| Backend API | FastAPI + Uvicorn (Python), background thread for the pipeline job |
| Frontend | React 19, TypeScript 7, Vite 8; no UI framework, custom SVG charts |
| Numerical methods | SLSQP (`scipy.optimize.minimize`), Ledoit-Wolf covariance shrinkage, multivariate Student-t simulation, GARCH(1,1)-t (`arch`), Newey-style first-passage formula (closed form) |
| Data providers | Yahoo Finance via `yfinance` (prices, dividends, fallback fundamentals); SEC EDGAR XBRL companyfacts (fundamental fallback) |
| Testing | `unittest` (engine), Playwright (frontend navigation) |

---

## System Requirements

- **OS:** Windows 10/11, macOS or Linux. Windows verified with Git Bash/PowerShell.
- **Python:** 3.x compatible with the scientific stack; verified on **Python 3.14.9** with `numpy 2.5`, `pandas 3.1`,
  `scipy 1.18`, `yfinance 1.8`, `fastapi 0.133`, `uvicorn 0.54`.
- **Node.js:** compatible with Vite 8 and TypeScript 7 (verified with Node **26.12.1**, npm 12.2.2).
- **Network:** outbound HTTPS to `query1.finance.yahoo.com`/Yahoo Finance endpoints, `data.sec.gov` and
  `www.sec.gov`. Offline runs work only from existing caches.
- No database, Docker or paid services required.

---

## Installation

Commands are Windows-compatible (Git Bash shown; PowerShell equivalents are identical except activation path).

### 1. Get the code

```bash
git clone https://github.com/modify0modify/esf-quant-gui.git
cd esf-quant-gui
```

### 2. Frontend dependencies (repository root → `esf-quant-ui`)

```bash
cd esf-quant-ui
npm ci
cd ..
```

### 3. Backend virtual environment (repository root → `The code itself`)

```bash
cd "The code itself"
python -m venv .venv
```

Activate it:

```powershell
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
```

```cmd
:: Windows Command Prompt
.venv\Scripts\activate.bat
```

```bash
# Git Bash / macOS / Linux
source .venv/Scripts/activate      # macOS/Linux: source .venv/bin/activate
```

Install dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python check_env.py
```

`requirements.txt` contains: `numpy`, `pandas`, `scipy`, `yfinance`, `openpyxl`, `matplotlib`, `arch`, `fastapi`,
`uvicorn`, `requests`. Versions are not pinned; the engine was verified with the versions listed under
[System Requirements](#system-requirements).

### 4. Optional environment file

```bash
cp .env.example .env
```

The backend reads these values from the environment if you export them (it does not auto-load `.env`):

| Variable | Required | Default | Meaning |
|---|---|---|---|
| `SEC_USER_AGENT` | Recommended | `ESF-Quant-GUI/1.0 research@example.com` | Sent on SEC requests as required by SEC policy. Use your own name and contact email. |
| `ESF_API_HOST` | No | `127.0.0.1` | API bind address |
| `ESF_API_PORT` | No | `8000` | API port (`--host`/`--port` flags also work) |

No API keys or paid credentials are required.

---

## Configuration

### Analytical parameters

All engine parameters live in **`The code itself/config.py`** (defaults) and are documented field-by-field in
`settings.py` (labels, units, help text). Main groups:

| Group | Keys (examples) | Meaning |
|---|---|---|
| Mandate | `CAPITAL`, `START_DATE`, `END_DATE`, `HORIZON_DAYS`, `SLEEVE_TARGET`, `DRIFT_BAND`, `OPT_TOL`, `BETA_LO`, `BETA_HI`, `BETA_TARGET` | Starting capital, competition window, sleeve targets (0.40/0.45/0.15), ±3% drift band, ±1% optimiser tolerance, beta band 0.50–0.65 |
| Position rules | `MIN_N` 12, `MAX_N` 18, `MIN_W` 0.02, `MAX_W[(sleeve,kind)]` | Name count, minimum weight, caps per sleeve/asset type |
| Return assumptions | `RF` 0.0435, `ERP` 0.05, `DEF_PREMIUM` 0.005, `W_CAPM` 0.60, `MOM_TILT` 0.01 | CAPM blend and momentum tilt |
| Data | `PRICE_HISTORY` `3y`, `EST_WINDOW` 504, `CACHE_HOURS` 12, `INFO_TTL_DAYS` 7, `MAX_FUNDAMENTAL_FETCH` 120, `MIN_COVERAGE` 0.98 | Download window, estimation observations, cache lifetimes |
| Gates | `MIN_ADV` (stock $25M, ETF $1M), `VOL_CAP[(sleeve,kind)]`, `MAX_KURT` 12, `MIN_ROE_CORE` 0.08, `MAX_DE` 2.5, `MIN_YIELD_CORE` 0.01, `MAX_PAYOUT` 0.85, `EXCLUDE_KEYWORDS`, `BLACKLIST` | Screening thresholds and exclusions |
| Selection | `SHORTLIST_K[(sleeve,kind)]`, `DEDUP_RHO`, `SCORE_WEIGHTS`, `STABILITY_DRAWS` 200, `STABILITY_NOISE` 0.20 | Shortlist sizes, correlation duplicate threshold, score weights, stability test |
| Risk model | `MC_PATHS` 20000, `T_DOF` 5, `SEED` 42, `CVAR_ALPHA` 0.95, `RUIN_FLOORS`, `PT_ALPHA`/`PT_BETA` 0.88, `PT_LAMBDA` 2.25 | Simulation and diagnostics |
| Monitor | `GARCH_SPIKE` 1.5, `EWMA_LAMBDA` 0.94, `SMA_DAYS` 200 | Alarm thresholds |
| Platform | `PLATFORM_CONFIRMED`, `STRICT_PLATFORM`, `BLOCKED` | Simulator confirmation list and blocklist |

### Editing from the interface

The **Configuration** workspace reads live values from `config.py` via `GET /api/config`. **Save changes** validates
the full set (sleeve sum = 100%, `MIN_N × MIN_W ≤ 100%`, `MIN_N ≤ MAX_N`, `BETA_LO < BETA_TARGET < BETA_HI`,
`OPT_TOL < DRIFT_BAND`, `RF ≤ 20%`, horizon 1–60, Monte Carlo ≥ 1000 paths, 2 < `T_DOF` ≤ 30, etc.), then writes the
changed parameters **directly into `The code itself/config.py`**: the assignment statement for each changed parameter
(scalars, the shared `BETA_LO, BETA_HI, BETA_TARGET` / `PT_ALPHA, PT_BETA, PT_LAMBDA` lines, and dicts such as
`SLEEVE_TARGET`, `MAX_W`, `VOL_CAP`, `SHORTLIST_K`, `DEDUP_RHO`, `MIN_ADV`, `BLOCKED`) is rewritten in place by an
AST-guided patcher (`settings._patch_config_py`); every other line and comment is left untouched, and the patched
file is compiled before it is written. A timestamped copy of the previous `config.py` is saved to `data/backups/`,
an entry is appended to `data/config_log.json`, and the running API process reloads `config` so the new values apply
immediately to the next pipeline run and to every response.

The saved values take effect on the **next pipeline run** — rerun the pipeline from the Pipeline workspace after
saving. **Back up config.py** writes an additional copy to `data/backups/`. To return to the shipped defaults, restore
a backup or `git checkout -- "The code itself/config.py"`.

### Holdings

`The code itself/data/holdings.csv` has columns `ticker,shares` and an optional `CASH,<dollars>` row. Edit it by hand
or from the Daily monitor workspace (Save holdings → `PUT /api/holdings`). If the file contains no positions, the
monitor prices the latest pipeline trade tickets as **planned holdings** and labels the source accordingly.

### Ports and addresses

| Service | Address | Set by |
|---|---|---|
| API | `http://127.0.0.1:8000` | `--host/--port`, `ESF_API_HOST/PORT`, `server.py` |
| Interface (dev/preview) | `http://localhost:5180` | `vite.config.ts` (`strictPort`) |
| Interface → API proxy | `/api/*` → `http://127.0.0.1:8000` | `vite.config.ts` `server.proxy` / `preview.proxy` |

If you change the API port, update the proxy target in `esf-quant-ui/vite.config.ts`.

---

## Running the Application

Use two terminals.

**Terminal 1 — backend API and engine** (working directory `The code itself`):

```bash
cd "The code itself"
# activate .venv first (see Installation)
python server.py                # http://127.0.0.1:8000
```

On start the server loads `data/cache/api_snapshot.json` if present. If there is no snapshot it launches a pipeline
run immediately in the background (the interface shows "Pipeline running…, stage n of 7" until it finishes).

**Terminal 2 — interface** (working directory `esf-quant-ui`):

```bash
cd esf-quant-ui
npm run dev                     # http://localhost:5180
```

Open **http://localhost:5180**.

**Verify it is running**

```bash
curl http://127.0.0.1:8000/api/health        # {"ok":true,...}
curl http://127.0.0.1:8000/api/status        # state: running | done | error, stages, log
curl http://localhost:5180/api/status        # same JSON through the Vite proxy
```

The interface shows a boot screen if the backend is unreachable ("Backend unavailable" with the start command).

**Production build** (optional):

```bash
cd esf-quant-ui
npm run build
npm run preview                 # still port 5180, still proxies /api to :8000
```

**Engine-only CLI** (no interface):

```bash
cd "The code itself"
python run_all.py                 # uses caches where fresh
python run_all.py --refresh       # forces new price + fundamentals downloads
python run_all.py --no-charts     # skips PNG charts
python monitor.py                 # daily monitor text report
```

The CLI and the API share `pipeline.py`; both write the same files to `outputs/`.

---

## Financial Data Sources

### Yahoo Finance via `yfinance` (primary)

- **Data types:** daily OHLCV history (3 years, `period=PRICE_HISTORY`), adjusted closes for returns
  (`auto_adjust=True` → split- and dividend-adjusted total-return series), trailing dividend events, next earnings
  dates (ticket check), and quote-summary fundamentals when reachable (`returnOnEquity`, `profitMargins`,
  `debtToEquity`, `payoutRatio`, `revenueGrowth`, `marketCap`, `dividendRate`/`yield`, expense ratios).
- **Coverage:** US-listed ETFs and stocks (the curated universe plus SPY benchmark).
- **Authentication:** none; no API key.
- **Frequency:** end-of-day, delayed (not real-time). The interface labels data as "Live data" meaning computed from
  the latest provider bars, with the last bar date shown in the footer.
- **Restrictions/limits:** unofficial endpoint subject to rate limiting and to cookie/crumb failures; in this
  environment the quote-summary endpoint intermittently returned `401 Invalid Crumb` because `fc.yahoo.com` was
  unreachable — the fundamentals layer detects this and falls back to SEC EDGAR. Data is delayed and for research
  use only; check Yahoo's terms before redistribution.
- **Documentation:** <https://ranaroussi.github.io/yfinance/>

### SEC EDGAR XBRL companyfacts (fundamental fallback and audit source)

- **Data types:** annual figures from 10-K/20-F filings: revenue, net income, stockholders' equity, liabilities,
  assets, dividends per share, diluted/basic EPS, shares outstanding; company name, SIC code/description.
- **Coverage:** US SEC registrants only (ETFs have no filings; some foreign or renamed tickers have no CIK mapping).
- **Authentication:** none, but SEC requires a descriptive `User-Agent` (`SEC_USER_AGENT`). Rate limit 10 req/s —
  the implementation uses 4 worker threads and caches responses for `INFO_TTL_DAYS`.
- **Frequency:** annual (latest fiscal year reported in a 10-K). Fundamentals carry `source` and `as_of` (fiscal
  period end) in the gate report / detail drawer.
- **Derived metrics:** ROE = net income / equity; profit margin = net income / revenue; D/E = liabilities / equity
  (liabilities from `Liabilities`, or assets − equity); payout = DPS / diluted EPS; revenue growth = YoY change;
  market cap = shares outstanding × last price; trailing yield = 12-month distributions / last price (from Yahoo).
- **Limitations:** only annual periods; XBRL tag selection is heuristic (uses the tag with the most recent period);
  missing values stay empty (never zero).
- **Documentation:** <https://www.sec.gov/search-filings/edgar-application-programming-interfaces>,
  <https://www.sec.gov/os/webmaster-faq#developers>

### Caching and freshness

| Cache | File | Policy |
|---|---|---|
| Prices | `data/cache/prices.pkl` | Reused for `CACHE_HOURS` (12h); `--refresh`, "Run with fresh data" or `refresh=true` forces download |
| Fundamentals | `data/cache/fundamentals.json` | Reused for `INFO_TTL_DAYS` (7 days); force refresh re-fetches |
| SEC responses | `data/cache/sec/*.json` | Same TTL; ticker→CIK map cached |
| Lookup / monitor prices | `data/cache/prices_lookup.pkl`, `prices_monitor.pkl` | 12h; monitor refresh forces a new download |
| Results snapshot | `data/cache/api_snapshot.json` | Written after every pipeline run; loaded on server restart |

The interface shows the last bar date, retrieval timestamp, providers and cache lifetimes in the footer and
Pipeline/Monitor metadata.

---

## Application Usage

| Workspace | What you do | Where data comes from |
|---|---|---|
| **Overview** | Read portfolio value, P&L vs capital, 60-session value path vs naive 60/40, KPIs (μ, σ, g, Sharpe, horizon CVaR), sleeve composition, largest positions, items needing attention | `/api/data` (monitor, comparison, navSeries) |
| **Pipeline run** | Start a run (**Run pipeline** uses fresh caches; **Run with fresh data** forces downloads), watch real stage status and console log, review pre-flight checks and files written to `outputs/` | `POST /api/pipeline/run` + polling `GET /api/status` |
| **Universe & screen** | Filter/inspect the gate report (ADV, volatility, beta, momentum, drawdown, last price, reasons), shortlist ranks/scores/stability, universe lists, per-name drawer with fundamentals source and date | `gateReport`, `shortlist`, `universe` from latest run |
| **Construction** | Compare objectives (Max g / Min var / Max Sharpe), frontier, sleeve allocation vs targets, constraint checks, per-position target/actual weights, caps, β, σ, μ, score | `comparison`, `frontier`, `tickets`, `muBeta` |
| **Trade tickets** | Review BUY tickets (shares, reference and limit price, estimated cost, weights, checks), copy order lines, mark tickets filled locally (session only; not an execution record), trade log | `tickets` from latest run |
| **Risk & scenarios** | Pick a portfolio to inspect its simulated terminal-wealth histogram, VaR/CVaR, GBM baseline, P(end < capital), historical VaR/CVaR with kurtosis, ruin/floor-breach table, prospect-theory diagnostic, comparison table and method register | `mcHist`/`mcHists`, `comparison`, `ruin`, `historicalRisk`, `theory` |
| **Daily monitor** | Re-price the book (**Refresh monitor** forces fresh prices and refits GARCH), review beta/vol/drift alerts, edit share counts and **Save holdings** (writes `data/holdings.csv` then re-prices) | `GET/POST /api/monitor*`, `PUT /api/holdings` |
| **Configuration** | Edit parameters in 9 groups with live feasibility checks, **Save changes** (validated, persisted, logged), **Back up config.py**, review change log | `GET/PUT /api/config`, `POST /api/config/backup` |

Typical end-to-end workflow:

1. Optionally adjust configuration and save.
2. Run the pipeline (fresh data on first use of the day).
3. Inspect Universe & screen → Construction → Trade tickets.
4. Check Risk & scenarios for the chosen and alternative portfolios.
5. Record actual fills in `data/holdings.csv` (or pick planned holdings) and use Daily monitor each trading day;
   when sleeve drift exceeds ±3% or beta leaves 0.50–0.65, review Construction/rebalance.

---

## Quantitative Methodology

All formulas are implemented in `The code itself/` and listed at runtime in the `theory` registry
(`outputs/theory_registry.csv`).

### Prices, returns, risk statistics

- Adjusted daily closes $P_{i,t}$ (total-return series from `yfinance` `auto_adjust=True`). Simple daily returns
  $r_{i,t} = P_{i,t}/P_{i,t-1} - 1$ over the last `EST_WINDOW` = 504 observations.
- Annualised volatility (1y): $\hat\sigma_i^{ann} = \sqrt{252}\,\operatorname{std}(r_{i,t})$.
- Excess kurtosis from `scipy.stats.kurtosis` (stocks only, cap 12).
- Beta vs SPY: $\beta_i = \operatorname{cov}(r_i, r_{SPY}) / \operatorname{var}(r_{SPY})$.
- Momentum 12–1: $P_{t-21}/P_{t-252} - 1$; 200-day SMA gap; 1y max drawdown
  $\min_t (P_t / \max_{s\le t} P_s - 1)$; median 60-day dollar volume (`ADV`).

### Covariance and expected returns

- Ledoit-Wolf shrinkage applied to the sample **correlation** matrix $S$ of standardised returns toward
  $\mu I$ (Ledoit & Wolf, 2004), with optimal intensity $\delta = \min(b^2, d^2)/d^2$; then rescaled by sample
  volatilities and annualised:
  $$\Sigma_{ij} = R_{ij}\,\hat\sigma_i \hat\sigma_j \cdot 252$$
  so each asset keeps its own sample variance.
- Expected arithmetic annual return (blend of CAPM and shrunk history, plus momentum tilt):
  $$\mu_i = w_{CAPM}\big(RF + \beta_i\,ERP + \mathbb{1}_{def}\,DEF\_PREMIUM\big) + (1-w_{CAPM})\,\operatorname{clip}\big(252\,\bar r_i,\,-0.10,\,0.25\big) + MOM\_TILT \cdot \operatorname{clip}(z^{sleeve}_i, -2, 2)$$
  with $w_{CAPM}=0.60$, $ERP=0.05$, $DEF\_PREMIUM=0.005$ for the defensive sleeve, $MOM\_TILT=0.01$ per within-sleeve
  z-score of 12–1 momentum.

### Screening, scoring, selection

- **Hard gates:** coverage ≥ 98% and ≥ 504 days; ADV ≥ $25M (stocks) / $1M (ETFs); annualised vol ≤ cap per
  (sleeve, kind) (defensive 9%, core ETF 22%, core stock 32%, thematic ETF 42%, thematic stock 50%); stock excess
  kurtosis ≤ 12; blacklist; excluded industries (keywords + sector `Energy`); stocks must be profitable; core stocks
  ROE ≥ 8%, dividend yield ≥ 1%, payout ≤ 85%; non-financial stocks D/E ≤ 2.5. ETFs are not subject to stock
  fundamental gates (their gates use price data and trailing distribution yield).
- **Scores:** within each (sleeve, kind) group, each weighted feature is z-scored, clipped to ±2.5 (zero when SD = 0)
  and summed with `SCORE_WEIGHTS` (e.g. defensive: −vol, −|β|, max drawdown, yield, −expense, mission; core: ROE,
  margin, −leverage, yield, −payout, −vol, ESG evidence, 0.5·momentum, 0.5·−expense; thematic: mission, margin,
  revenue growth, −vol, 0.5·momentum, 0.5·−expense).
- **De-duplication:** walk names by descending score per bucket; drop a name if its correlation with an already
  chosen name exceeds `DEDUP_RHO` (0.995 defensive, 0.85 core/thematic). Keep top `SHORTLIST_K` per bucket
  (defensive ETF 8, core ETF 3, core stock 12, thematic ETF 4, thematic stock 8).
- **Stability:** 200 re-rankings with every score weight multiplied by an independent U(0.8, 1.2) draw; the
  shortlist frequency is reported as `stability`.

### Portfolio optimisation

Maximises expected geometric growth (with ridge diversification penalty $\lambda_r w^\top w$, escalated through
`RIDGE_SCHEDULE` = [0.02, 0.1, 0.3, 1, 3] until the name count is within [12, 18] and every weight ≥ 2%):
$$\max_w \; w^\top \mu - \tfrac12 w^\top \Sigma w - \lambda_r w^\top w$$
subject to $\sum_i w_i = 1$, $w^\top \mathbf{1}_{sleeve\,s} \in [target_s - 0.01,\, target_s + 0.01]$,
$\beta_p = w^\top\beta \in [0.50, 0.65]$, $0 \le w_i \le cap_{(sleeve,kind)}$ (20% defensive ETF, 25% core ETF, 6% core
stock, 10% thematic ETF, 5% thematic stock), solved with SLSQP (`maxiter` 1000, `ftol` 1e-12). Alternative objectives:
`min_var` (minimise $w^\top\Sigma w$), `max_sharpe` (maximise $(w^\top\mu - RF)/\sqrt{w^\top\Sigma w}$), `max_ret`,
under identical constraints. The efficient frontier is traced by minimising variance at target returns between the
min-variance and max-return solutions. Leave-one-out contributions renormalise the removed name's sleeve among peers.

### Trade tickets

- Shares: $n_i = \lfloor w_i \cdot CAPITAL / P_i \rfloor$, then greedy whole-share additions while the weight gap to
  target is ≥ −0.5% and cash allows. Limit price = $1.005 \times$ last close; estimated cost = $n_i P_i$.
- Checks: `VERIFY TICKER EXISTS IN SIMULATOR` for ETFs not in `PLATFORM_CONFIRMED`; `EARNINGS <date> INSIDE WINDOW`
  if the next earnings date (Yahoo) falls between `START_DATE` and `END_DATE`.
- Hypotheses and tickets are proposals (`trade_log.csv` status `PLANNED`); no order is transmitted.

### Risk model

- **Multivariate Student-t Monte Carlo** (buy-and-hold, dollar paths): daily shocks
  $\varepsilon_t = L z_t \sqrt{(\nu-2)/W_t}$ with $L L^\top = \Sigma/252$, $z_t \sim N(0,I)$, one shared
  $W_t \sim \chi^2_\nu$ per path-day (tail dependence), $\nu=5$, $n=20{,}000$, horizon 13 trading days, seed 42;
  daily drift $\mu/252$, floor at −99% per day. Terminal loss $L = CAPITAL - V_T$;
  $VaR_{95} = Q_{0.95}(L)$, $CVaR_{95} = E[L \mid L \ge VaR]$.
- **GBM closed form baseline:** $\log(V_T/V_0) = (\mu - \tfrac12 \sigma^2)T + \sqrt{T} L Z$ for comparison (thinner tail).
- **Historical risk:** 1-day VaR/CVaR of portfolio returns and rolling 13-day compounded returns at 95%; excess kurtosis.
- **Ruin / floor breach:** growth $g = \mu_p - \tfrac12\sigma_p^2$, adjustment coefficient $R = 2g/\sigma_p^2$, barrier
  $b = -\ln(1-f)$ for floors $f \in \{0, 2\%, 5\%, 10\%\}$; infinite-horizon bound $\psi \le e^{-Rb}$; finite-horizon
  first-passage
  $\psi(T) = \Phi\!\big(\tfrac{-b-gT}{\sigma\sqrt T}\big) + e^{-2gb/\sigma^2}\Phi\!\big(\tfrac{-b+gT}{\sigma\sqrt T}\big)$;
  Monte Carlo probability of the simulated path minimum breaching the floor.
- **Prospect-theory diagnostic:** $v(x)=x^{\alpha}$ for $x\ge0$, $-\lambda(-x)^{\beta}$ for $x<0$ on percentage
  returns ($\alpha=\beta=0.88$, $\lambda=2.25$), certainty equivalent by inversion.

### Daily monitor

- Re-prices holdings at the latest adjusted close; portfolio beta is the value-weighted 252-day beta vs SPY.
- One-day-ahead annualised volatility per holding and for the portfolio from GARCH(1,1)-t (`arch`, mean constant,
  returns ×100, forecast variance scaled back and annualised with √252); falls back to EWMA(0.94) if fitting fails.
- Spike ratio = forecast / realised (1y) volatility; status `TRIM` when ratio > 1.5 **and** price below the
  200-day SMA, `WATCH` when ratio > 1.5 only, otherwise `OK`.
- Alerts: sleeve drift beyond ±3% of target, beta outside 0.50–0.65, trim candidates; informational notes when
  inside bands.

**Interpretation caveats:** expected returns, VaR/CVaR and ruin probabilities are model outputs conditional on the
assumptions above (CAPM blend, sample covariance, Student-t tails) and historical data; they are not forecasts or
guarantees. Historical performance does not predict future results.

---

## API Reference

Base URL `http://127.0.0.1:8000`. All responses are JSON. Errors use `{"detail": "..."}` with 4xx/5xx status.

| Method | Path | Request | Response | Errors |
|---|---|---|---|---|
| GET | `/api/health` | — | `{ok, time}` | — |
| GET | `/api/status` | — | `{state: idle\|running\|done\|error, stage, stageCount, log[], error, startedAt, finishedAt, durationMs, refresh, hasData, stages[]}` | — |
| POST | `/api/pipeline/run` | optional `{refresh: bool}` | `202 {started: true}` — runs in background | `409` if a run is in progress |
| GET | `/api/data` | — | Full interface payload: `meta, mandate, tickets[], gateReport[], shortlist[], muBeta[], comparison[], ruin[], historicalRisk[], frontier[], theory[], mcHist, mcHists{}, navSeries[], pipeline{}, universe{}, riskParams{}, monitor, monitorError, config{}, configLog[]` | `503` if no run yet |
| GET | `/api/monitor` | `?refresh=true` optional | Monitor snapshot `{asOf, retrievedAt, source, priceSource, value, cash, pnl, beta, forecastVol, realisedVol, model, holdings[], sleeveActual{}, alerts[]}` | `503` if no holdings/prices |
| POST | `/api/monitor/refresh` | — | Same snapshot after forcing fresh prices and GARCH refit | `502` provider error, `503` no holdings |
| GET | `/api/config` | — | `{groups: {group: [{key,label,type,value,unit?,help?,group}]}, log[], errors{}}` | — |
| PUT | `/api/config` | `{changes: {KEY: value}}` (canonical units: decimals for `pct`) | `{ok: true, groups, log, note}` | `400` bad body / unknown key, `422 {ok:false, errors{KEY: message}}` validation failure |
| POST | `/api/config/backup` | — | `{ok, file}` (`data/backups/config_<stamp>.py.bak`) | — |
| GET | `/api/holdings` | — | `{holdings: [{ticker, shares}], file}` | — |
| PUT | `/api/holdings` | `{holdings: {TICKER: shares}, cash: number}` | `{ok, rows, file}` writes `data/holdings.csv` | `400` invalid counts / cash |
| GET | `/api/securities/search` | `?q=` substring on ticker or description | `{results: [{ticker,kind,sleeve,mission,curated}], total}` | — |
| GET | `/api/securities/{ticker}` | — | `{ticker, lastPrice, lastBar, observations, firstBar, annVol1y, beta1y, sma200Gap, fundamentals{...source, as_of}, source}` | `400` bad format, `404` no history, `502` provider error |

The pipeline job is single-flight: while it runs, `POST /api/pipeline/run` returns 409 and the interface polls
`/api/status` every 1.2 s. Stage progress is reported only for stages that have actually completed; no artificial
progress percentages are produced.

---

## Testing and Validation

### Engine unit tests (executed)

```bash
cd "The code itself"
python -m unittest discover tests -v
```

10 tests cover: growth rate vs realised log growth, prospect-theory loss aversion, logit function, ruin-bound
properties, VaR/CVaR, GARCH recursion, Student-t shock variance/tail dependence, simulated correlation, shrunk
covariance positive-definiteness and variance preservation, optimiser constraints. Verified result in this
environment: **10 of 10 passed**.

### Frontend build (executed)

```bash
cd esf-quant-ui
npm run build        # tsc -b && vite build — passed
```

### Playwright navigation tests

```bash
cd esf-quant-ui
npx playwright install chromium
npx playwright test
```

`tests/navigation.spec.ts` checks every workspace's sidebar navigation, direct hash navigation and reload, with no
page errors. The browser binaries were **not installed** in the verification environment, so this suite could not
be executed here; the same routes were verified manually in a live browser against the running backend (below).

### Functional validation performed (genuine external data)

- Backend started; `GET /api/health`, `/api/status`, `/api/data` returned 200; first-time startup launched a real
  pipeline run (80 candidates, 40 passed gates, 30 shortlisted, 13 positions; ~38–46 s warm, real downloads when cold).
- Real data requests: `yfinance` price download for the full universe (753 sessions to 2026-12-24); SEC EDGAR
  companyfacts for 62 stocks (40 s cold), with Yahoo quote-summary later verifying for a single-ticker lookup.
- Every workspace rendered live results with no error boundary triggered; the Pipeline page displayed real
  per-stage timings and progress while a run executed and reloaded results on completion.
- Configuration: changed RF 4.35% → 4.5% in the interface → saved, verified the `RF = ...` line in `config.py`,
  the backup file and the change log, reloaded the running config, then reverted to 4.35% (config.py back to its
  committed text); invalid sleeve sum rejected with HTTP 422; unknown key rejected 400; backup written.
- Monitor: **Refresh monitor** refetched prices and refitted GARCH (new `retrievedAt`); **Save holdings** with an
  edited share count wrote `data/holdings.csv` and re-priced the book; holdings file restored afterwards.
- `GET /api/securities/MSFT` returned live metadata and Yahoo fundamentals; invalid symbol returned 404.
- `python run_all.py --no-charts` CLI path produced all CSVs, cards and the Excel workbook.

Local fixture-based testing: `tests/fixtures/demo.json` (archived dataset) is **not** loaded by the application; it is
kept only as a schema reference for the data generator `tools/build_demo_data.py`.

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Interface shows "Backend unavailable" | Start `python server.py` in `The code itself` (venv activated). Check port 8000 is free (`netstat -ano \| grep :8000`). |
| Boot screen stuck on "Pipeline running…" | First run is downloading 3 years of prices and fundamentals (1–2 min cold). Watch `GET /api/status` for the current stage; check the server console for errors. |
| `ModuleNotFoundError: fastapi/uvicorn/arch/...` | Activate `.venv` and `python -m pip install -r requirements.txt`. |
| `npm ci` fails | Use a Node version compatible with Vite 8; run inside `esf-quant-ui`. |
| Port 5180 in use | Stop the other process; Vite uses `strictPort`. |
| API port changed, interface gets 404/502 on `/api` | Update the proxy target in `esf-quant-ui/vite.config.ts`. |
| Fundamentals show `n/a` for ETFs / expense ratio missing | Expense ratios come only from Yahoo quote-summary, which is intermittently unavailable (cookie/crumb 401). Re-run later or set values in the curated config; the app does not invent them. |
| Many stocks fail "not profitable / no data" | In SEC-fallback mode, tickers without a CIK mapping or without usable XBRL tags have no fundamentals and fail the profitability gate honestly. See `outputs/gate_report.csv` (`reasons`, `source`, `as_of`) and the pre-flight "Fundamental data coverage" check. |
| Yahoo download slow / empty | Yahoo rate-limits bursts. Wait and rerun with `--refresh`; prices are cached for 12 h so subsequent runs are fast. |
| `401 Invalid Crumb` / cookie messages in console | `yfinance` chatter when quote-summary is unreachable; the engine falls back to SEC EDGAR. Not fatal. |
| SEC returns 403 | Set `SEC_USER_AGENT` to `AppName your-email@example.com`. |
| Optimiser: "no feasible portfolio" | Beta band unreachable with the current shortlist or constraints too tight. Inspect `outputs/shortlist.csv`; widen `BETA_LO/HI` or loosen a gate deliberately. |
| "No shortlisted names for sleeve …" | All names in a sleeve failed gates (often fundamentals missing). Inspect `outputs/gate_report.csv`. |
| Pre-flight "Fundamental data coverage" fails | Coverage below `MIN_COVERAGE` (98%) — usually SEC-fallback gaps. Review source column; do not set missing values to zero. |
| Monitor "No holdings to monitor" | `data/holdings.csv` is empty and no trade tickets exist. Run the pipeline first or add holdings. |
| Monitor refresh slow (20–60 s) | It forces a fresh price download and fits GARCH(1,1)-t for every holding; `arch` may print `DataScaleWarning` (harmless). |
| Playwright: "Executable doesn't exist" | Run `npx playwright install chromium` in `esf-quant-ui`. |
| Config saved but results unchanged | Values are written to `config.py` immediately but results are computed at run time — click **Run pipeline**. |
| Restore default configuration | Restore a copy from `The code itself/data/backups/` or run `git checkout -- "The code itself/config.py"`, then restart the server. |

---

## Known Limitations

- **Data:** end-of-day delayed prices only; US-listed USD securities only; fundamentals are annual, tag-heuristic and
  may be missing (especially in SEC fallback mode for non-US filers); ETF expense ratios depend on Yahoo
  availability; trailing yields are computed from distributions over the last 365 days divided by last price.
- **Provider dependency:** Yahoo endpoints are unofficial and rate-limited; without network access the app runs only
  from caches and will report failures honestly.
- **Model:** expected returns are a fixed-weight CAPM/history blend with assumed ERP/RF; covariance is a shrunk
  sample estimate from 504 days; Student-t ν = 5 and seed 42 are assumptions chosen in config; no transaction costs,
  taxes, slippage, short sales, leverage or FX; optimisation may be infeasible; portfolio is long-only and fully
  invested within weighted sleeves (cash only from share rounding).
- **Monitoring:** GARCH fits can fail to converge (EWMA fallback used); "planned holdings" are priced at the ticket
  reference price, so P&L starts at 0 until real fills are entered.
- **Backend operational:** single pipeline job at a time, no cancellation endpoint, progress via polling; snapshot is
  a JSON file rather than a database; API is unauthenticated and intended for localhost use only.
- **Interface:** ticket "filled" marks and the trade log status are browser-session state; no PDF export; Playwright
  suite not executed in this environment due to missing browser binaries; the archived `tests/fixtures/demo.json`
  remains in the repo as a schema fixture only.
- **Scope:** this is a research and planning tool — it does not execute or route trades and is not investment advice.

---

## References

- yfinance documentation — <https://ranaroussi.github.io/yfinance/>
- SEC EDGAR application programming interfaces — <https://www.sec.gov/search-filings/edgar-application-programming-interfaces>
- SEC XBRL companyfacts API — <https://www.sec.gov/edgar/sec-api-documentation>
- SEC developer policy / user-agent requirement — <https://www.sec.gov/os/webmaster-faq#developers>
- FastAPI documentation — <https://fastapi.tiangolo.com/>
- Uvicorn documentation — <https://www.uvicorn.org/>
- `arch` (GARCH) documentation — <https://bashtage.github.io/arch/>
- Vite server options (proxy) — <https://vite.dev/config/server-options>
- Playwright documentation — <https://playwright.dev/>
- Ledoit, O. & Wolf, M. (2004), *A well-conditioned estimator for large-dimensional covariance matrices*,
  Journal of Multivariate Analysis 88(2) — method implemented in `estimate.py`.

---

## Disclaimer

<<<<<<< Updated upstream
### No shortlisted candidates

Inspect `outputs/gate_report.csv` to see which screening criteria rejected candidates. Review the input data and configuration before changing gates.

### No feasible optimised portfolio

Inspect `outputs/shortlist.csv` and the beta constraints `BETA_LO`/`BETA_HI` in `config.py`. Do not loosen risk constraints without understanding the consequences.

### Market data retrieval problems

Check connectivity and ticker validity, then consider:

```bash
python run_all.py --refresh
```

### Charts fail

Run without charts to isolate the issue:

```bash
python run_all.py --no-charts
```

### GUI does not show newly generated Python results

This is a prototype, more user friendly features will be added later.

### Frontend

Edit `esf-quant-ui/src/`, use `npm run dev` for local development, and run `npm run build` to validate compilation.

### Quantitative engine

Modules separate data acquisition, screening, estimation, optimisation, risk, monitoring, tickets, and plotting. When changing models, document assumptions, test numerical stability, and verify generated outputs.

Review any committed datasets and reports for sensitive information. Python dependencies are currently unpinned in `requirements.txt`, so exact environment reproducibility is not guaranteed.

### Known limitations

- GUI pipeline execution is simulated, not connected to Python.
- GUI configuration is not synchronised with `config.py`.
- Market data and model assumptions can materially affect results.
- Optimisation may be infeasible for some constraints or shortlists.


## Additional documentation

There is none.
=======
All outputs are model results based on historical data and stated assumptions. They are not forecasts, guarantees
or personal financial advice. Proposed trade tickets are not executed transactions; verify ticker availability on
your trading platform before placing orders.
>>>>>>> Stashed changes
