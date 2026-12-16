# ESF Quant

**Quantitative Portfolio Research, Optimisation and Risk Management**

**Status:** In development | **Frontend version:** 0.1.0

[Repository](https://github.com/modify0modify/esf-quant-gui)

## Overview

ESF Quant combines a Python quantitative investment research engine with a React/TypeScript browser interface. The engine builds an investment universe, screens securities, estimates returns and risk, optimises portfolios, generates proposed trade tickets, and exports reports.

> **Important:** The graphical interface is currently a standalone prototype. Its pipeline animation is simulated and **does not execute the Python models**. Run the quantitative engine separately. Proposed trades are not actual executions.

## Contents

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
- [Development and limitations](#development-and-limitations)
- [Disclaimer and licensing](#disclaimer-and-licensing)

## Features

- Market data retrieval and investment universe construction
- Rule-based security screening and shortlist generation
- Expected return, covariance, and beta estimation
- Ledoit-Wolf covariance shrinkage
- Maximum-growth, minimum-variance, and maximum-Sharpe portfolio optimisation
- Benchmark and alternative portfolio comparison
- Historical risk assessment and Student-t Monte Carlo simulation
- Proposed trade tickets, trade logs, and holdings templates
- CSV, Excel, Markdown, and PNG reporting
- Browser-based interface for navigating research views (currently demonstration data)

## Requirements

Install:

- Git
- Python 3 and pip (use a compatible version for the listed scientific packages)
- Node.js and npm compatible with the repository's Vite version
- A modern web browser
- Internet access for fetching market data

The Python dependencies are `numpy`, `pandas`, `scipy`, `yfinance`, `openpyxl`, `matplotlib`, and `arch`.

The frontend declares React 19, TypeScript 7, and Vite 8 dependencies. Consult `esf-quant-ui/package.json` for exact ranges.

## Installation

### 1. Clone

```bash
git clone https://github.com/modify0modify/esf-quant-gui.git
cd esf-quant-gui
```

If the repository is private, authenticate with a GitHub account that has access.

### 2. Install the frontend

```bash
cd esf-quant-ui
npm ci
cd ..
```

`npm ci` uses the committed lockfile. `npm install` is an alternative when deliberately updating dependencies.

### 3. Install the Python engine

From the repository root:

```bash
cd "The code itself"
python -m venv .venv
```

Activate the virtual environment:

**Windows PowerShell**

```powershell
.\.venv\Scripts\Activate.ps1
```

**Windows Command Prompt**

```cmd
.venv\Scripts\activate.bat
```

**macOS/Linux**

```bash
source .venv/bin/activate
```

Then install packages:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On platforms where `python` is not available, use the appropriate `python3` or Python launcher command consistently.

## Run the GUI

In a terminal, from the repository root:

```bash
cd esf-quant-ui
npm run dev
```

Open **http://localhost:5180** in your browser. The configured development server uses port **5180** and strict port enforcement. Stop it with `Ctrl+C`.

To create and preview a production build:

```bash
npm run build
npm run preview
```

The build script runs TypeScript compilation followed by Vite. The preview script also uses port 5180. If the port is occupied, stop the existing process before retrying.

## Run the quantitative engine

In a **separate terminal**, from the repository root:

```bash
cd "The code itself"
```

Activate the Python environment as described above, then:

```bash
python check_env.py
python run_all.py
```

Available options:

```bash
python run_all.py --refresh      # Force fresh price data
python run_all.py --no-charts    # Skip PNG chart generation
python run_all.py --refresh --no-charts
python run_all.py --help
```

The program writes reports to the directory configured by `OUT_DIR` in `config.py` (normally the engine's `outputs/` directory).

**Note:** Starting a run in the GUI does not invoke these commands. There is no verified automatic frontend-to-Python integration in the inspected version.

## How the pipeline works

The main script `run_all.py` executes seven stages:

1. **Universe and prices:** Build candidate universe and download historical prices and volumes.
2. **Screen:** Apply screening gates, generate gate report and shortlist; stop if a required sleeve has no candidates.
3. **Estimate:** Compute returns, covariance with Ledoit-Wolf shrinkage, beta, and expected returns.
4. **Optimise:** Evaluate `max_g`, `min_var`, and `max_sharpe` objectives. The maximum-growth solution is the default proposed portfolio.
5. **Trade tickets:** Round target weights to share quantities, assess realised allocations, and prepare proposed transactions.
6. **Risk report:** Compare alternative portfolios, compute historical and simulated risk, and optionally create charts.
7. **Excel workbook:** Export research results into a multi-sheet workbook.

### Comparison strategies

The engine considers the selected maximum-growth portfolio alongside feasible minimum-variance and maximum-Sharpe portfolios, equal weighting of the selected securities, a 100% SPY benchmark, and a 60% SPY / 40% defensive benchmark.

### Risk metrics

Reported metrics include expected annual return, volatility, growth, Sharpe ratio, beta, 95% VaR/CVaR estimates, and floor-breach probabilities. Monte Carlo results depend on the assumptions and parameters in the source code and should not be interpreted as forecasts or guarantees.

## Interface sections

The React app defines these routes:

| Section | Purpose |
|---|---|
| Overview | Research dashboard |
| Pipeline | Pipeline stages and simulated run progress |
| Universe | Asset universe and screening presentation |
| Portfolio | Portfolio allocations and objective views |
| Tickets | Proposed transaction information |
| Risk | Portfolio risk information |
| Monitor | Monitoring and alerts |
| Configuration | Configuration interface |

The GUI's simulated run finishes with a notification stating that no models were executed. Its settings should not be assumed to alter the Python configuration.

## Configuration

Edit **`The code itself/config.py`** to configure the quantitative engine. Parameters referenced by the runner include:

| Setting | Meaning |
|---|---|
| `SLEEVE_TARGET` | Target allocations by sleeve |
| `BETA_LO`, `BETA_HI` | Permitted portfolio beta interval |
| `DRIFT_BAND` | Allowed allocation drift |
| `START_DATE` | Date used in planned trade records |
| `HORIZON_DAYS` | Risk simulation horizon |
| `T_DOF` | Student-t degrees of freedom |
| `OUT_DIR` | Output directory |

Review and validate constraints before running. An overly restrictive beta interval can make optimisation infeasible. Changes in `config.py` affect the Python engine, not automatically the GUI.

## Generated outputs

The engine's `run_all.py` creates the following files during a successful run:

| File | Description |
|---|---|
| `gate_report.csv` | Security screening gate results |
| `shortlist.csv` | Shortlisted candidates |
| `mu_beta.csv` | Expected returns and beta estimates |
| `trade_tickets.csv` | Proposed trades and checks |
| `trade_log.csv` | Planned transaction log |
| `selection.csv` | Selected securities and shares |
| `holdings_template.csv` | Template to record actual fills |
| `selection_cards.md` | Selection research cards |
| `comparison.csv` | Portfolio comparisons |
| `ruin_table.csv` | Floor-breach/ruin analysis |
| `historical_risk.csv` | Historical risk statistics |
| `theory_registry.csv` | Quantitative formula registry |
| `portfolio_workbook.xlsx` | Consolidated Excel report |

Unless `--no-charts` is used, the engine attempts to generate:

- `frontier.png`
- `mc_distribution.png`
- `ruin.png`
- `logit_illustration.png`

Chart failures may be reported while other outputs continue to generate.

The Excel workbook includes `Trades`, `Comparison`, `Ruin`, `HistRisk`, `Frontier`, `Shortlist`, `GateReport`, and `Theory` sheets.

### Recording holdings

After reviewing proposed tickets, update `holdings_template.csv` with **actual** fills and place the appropriate holdings data in `The code itself/data/holdings.csv`, following the template's instructions. Do not treat proposed orders as executed trades.

## Project structure

```text
esf-quant-gui/
├── Guide 1.docx
├── The code itself/
│   ├── check_env.py
│   ├── config.py
│   ├── data.py
│   ├── estimate.py
│   ├── monitor.py
│   ├── optimize.py
│   ├── plots.py
│   ├── requirements.txt
│   ├── risk.py
│   ├── run_all.py
│   ├── screen.py
│   ├── theory.py
│   ├── tickets.py
│   ├── data/
│   ├── outputs/
│   └── tests/
└── esf-quant-ui/
    ├── index.html
    ├── package.json
    ├── package-lock.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── tools/
    └── src/
        ├── App.tsx
        ├── main.tsx
        ├── assets/
        ├── components/
        ├── data/
        ├── lib/
        ├── pages/
        └── styles/
```

Generated dependencies and caches are omitted from this overview.

## Troubleshooting

### `python` is not recognised

Verify Python installation and PATH. On macOS/Linux, try `python3 --version` and use `python3` to create the environment.

### `ModuleNotFoundError`

Activate `.venv` and run:

```bash
python -m pip install -r requirements.txt
```

### `npm ci` fails

Check `node --version` and `npm --version`; use a Node.js version compatible with the declared Vite version. Ensure you are inside `esf-quant-ui`.

### Port 5180 is occupied

Stop the process using port 5180. The Vite scripts use `--strictPort` and do not automatically switch to another port.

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

This is expected in the current prototype: the two components are not automatically integrated.

## Development and limitations

### Frontend

Edit `esf-quant-ui/src/`, use `npm run dev` for local development, and run `npm run build` to validate compilation.

### Quantitative engine

Modules separate data acquisition, screening, estimation, optimisation, risk, monitoring, tickets, and plotting. When changing models, document assumptions, test numerical stability, and verify generated outputs.

### Recommended repository hygiene

Add a `.gitignore` for generated directories and secrets, for example:

```gitignore
node_modules/
dist/
.venv/
__pycache__/
*.pyc
.env
.env.local
```

Review any committed datasets and reports for sensitive information. Python dependencies are currently unpinned in `requirements.txt`, so exact environment reproducibility is not guaranteed.

### Known limitations

- GUI pipeline execution is simulated, not connected to Python.
- GUI configuration is not synchronised with `config.py`.
- Market data and model assumptions can materially affect results.
- Optimisation may be infeasible for some constraints or shortlists.
- The project is not a verified production brokerage or automated trade execution system.

### Suggested roadmap (not implemented)

1. Introduce a Python API layer and connect GUI controls to real execution.
2. Stream pipeline progress, errors, and generated results to the frontend.
3. Persist and validate editable configuration.
4. Add automated tests, CI, dependency pinning, and deployment documentation.
5. Introduce authentication and security controls before exposing sensitive data.

## Additional documentation

See [`Guide 1.docx`](Guide%201.docx) for accompanying project documentation.

## Disclaimer and licensing

This project is intended for research and education. It does not provide personalised investment advice. Estimated returns, risk measures, and simulations are uncertain and do not guarantee future performance. Independently verify all data, assumptions, and proposed transactions before making financial decisions.

No root-level software licence was observed in the inspected repository. Do not assume reuse or redistribution rights without permission from the copyright holder.
