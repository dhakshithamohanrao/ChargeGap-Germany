# ChargeGap Germany

**Where is Germany's public EV charging falling behind future demand, and where do new chargers help most?**

ChargeGap Germany is an end-to-end data science project by **Dhakshitha Mohan Rao**. It forecasts EV adoption per district (Landkreis or kreisfreie Stadt), estimates how much of that demand really needs public charging, compares it with installed AC and fast DC capacity, and ranks districts by charging gap, with uncertainty and an explanation for every ranking. A backtest checks whether the flagged districts are where capacity was later built.

![Demo of the dashboard](docs/demo.gif)

> **Data note.** The repository ships a synthetic sample (`data/sample/`) in the same layouts as the real public sources, so everything runs from a fresh clone. District names and approximate centroids are real; every count is simulated. See [docs/data_sheet.md](docs/data_sheet.md) to switch to real downloads.

## Contents

- [Quick start](#quick-start)
- [Step-by-step setup](#step-by-step-setup)
- [What each command does](#what-each-command-does)
- [The dashboard](#the-dashboard)
- [Results on the sample](#results-on-the-sample)
- [Technical walkthrough](docs/technical_walkthrough.md)
- [Architecture](#architecture)
- [Project structure](#project-structure)
- [Using real data](#using-real-data)
- [Tests, CI, Docker and API](#tests-ci-docker-and-api)
- [Deploying a live link](#deploying-a-live-link)
- [Limitations](#limitations)

## Quick start

Requires **Python 3.10, 3.11 or 3.12** and Git.

```bash
git clone https://github.com/dhakshithamohanrao/ChargeGap-Germany.git
cd ChargeGap-Germany
python -m venv .venv
# Windows (PowerShell):  .venv\Scripts\Activate.ps1
# macOS / Linux:         source .venv/bin/activate
pip install -e ".[dev,api]"
python pipelines/run_all.py
streamlit run app/streamlit_app.py
```

Open http://localhost:8501. The full pipeline takes under a minute on a laptop.

You can also skip the pipeline: the precomputed results in `data/artifacts/` are committed, so `pip install -r requirements.txt` followed by `streamlit run app/streamlit_app.py` opens the dashboard straight away.

## Step-by-step setup

### 1. Get the code

```bash
git clone https://github.com/dhakshithamohanrao/ChargeGap-Germany.git
cd ChargeGap-Germany
```

### 2. Create and activate a virtual environment

Windows (PowerShell):

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell blocks the activation script, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once, or use `.venv\Scripts\activate.bat` from Command Prompt.

macOS / Linux:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
```

In VS Code, press `Ctrl+Shift+P` → **Python: Select Interpreter** → pick `.venv`.

### 3. Install

```bash
python -m pip install --upgrade pip
pip install -e ".[dev,api]"
```

This installs the `chargegap` package in editable mode with the tools for tests, notebooks and the API. Check it worked:

```bash
python -c "import chargegap; from chargegap.utils.config import load_config; print(chargegap.__version__, load_config()['seed'])"
```

Expected output: `1.0.0 42`.

### 4. Rebuild everything with one command

```bash
python pipelines/run_all.py
```

Add `--sample` to regenerate the synthetic sample data first (it is deterministic, seed 42). Every stage can also run on its own:

```bash
python pipelines/run_ingestion.py    # raw files -> validated, harmonized tables in data/interim
python pipelines/run_features.py     # district-year features in data/processed
python pipelines/run_forecast.py     # backtest of 8 models, model selection, forecasts with intervals
python pipelines/run_scoring.py      # AC/DC gap scores, rank stability, budget allocation, scenarios
python pipelines/run_evaluation.py   # retrospective validation, sensitivity, bias, benchmark, error analysis
```

### 5. Open the dashboard

```bash
streamlit run app/streamlit_app.py
```

### 6. Look at the experiments (optional)

Each run logs parameters and metrics to a local MLflow database:

```bash
mlflow ui --backend-store-uri sqlite:///mlflow.db
```

Then open http://localhost:5000. Set `CHARGEGAP_NO_MLFLOW=1` to switch tracking off.

### 7. Run the tests

```bash
pytest
ruff check .
mypy src --ignore-missing-imports
```

### 8. Re-run the notebooks (optional)

```bash
python scripts/make_notebooks.py
```

This rewrites and executes `notebooks/01_eda` to `05_error_analysis` against the current results. You can also open them in VS Code or Jupyter.

## What each command does

| Command | Output | Time |
|---|---|---|
| `python scripts/make_sample_data.py` | `data/sample/*.csv` (78 districts, 2015-2024, about 7,000 charge points) | 2 s |
| `python pipelines/run_ingestion.py` | `data/interim/*.parquet`, `reports/ingestion_log.json` (rows dropped and why, boundary changes, drift check) | 2 s |
| `python pipelines/run_features.py` | `data/processed/features.parquet` | 1 s |
| `python pipelines/run_forecast.py` | `reports/forecast_comparison.csv`, `data/artifacts/forecasts.parquet`, `model_selection.json` | 25 s |
| `python pipelines/run_scoring.py` | `data/artifacts/gap_scores.parquet`, `budget_allocation.parquet`, `scenarios.parquet` | 1 s |
| `python pipelines/run_evaluation.py` | `data/artifacts/backtest.parquet`, `reports/results.md` and the evaluation artifacts | 8 s |
| `python pipelines/flow.py` | Same as `run_all.py`, orchestrated with Prefect (`pip install -e ".[orchestration]"`) | 35 s |
| `uvicorn api.main:app` | Read-only API on http://127.0.0.1:8000/docs | |

## The dashboard

Seven pages, all reading small precomputed files, with the disclaimer on every page.

| Page | What you get |
|---|---|
| Overview | Headline numbers and the top 10 gap districts |
| Gap map | District map coloured by combined, AC or DC gap, filterable by year |
| Ranking | Every district with rank stability, 80% rank range, drivers and the baseline rank |
| District detail | Forecast fan chart, required vs installed capacity, a fact-checked brief and a one-click PDF report |
| Forecast and backtest | Model accuracy, retrospective validation, sensitivity, bias, AFIR benchmark, worst forecasts |
| Scenarios and budget | Where the next 100 chargers go, plus sliders for EV growth and extra fast chargers |
| About the data | Sources, licences, limits and what the tool must not be used for |

| | |
|---|---|
| ![Overview](docs/screenshots/01_overview.png) | ![Gap map](docs/screenshots/02_gap_map.png) |
| ![Ranking](docs/screenshots/03_ranking.png) | ![District detail](docs/screenshots/04_district_detail.png) |
| ![Forecast and backtest](docs/screenshots/05_forecast_backtest.png) | ![Scenarios](docs/screenshots/06_scenarios.png) |

## Results on the sample

All numbers come from `reports/results.md`, which the pipeline regenerates. They describe the synthetic sample, not real districts.

**Forecasting** (WAPE on a rolling-origin backtest, cut-offs 2019-2023; lower is better):

| Model | 1 year | 2 years | 3 years |
|---|---|---|---|
| Naive (bar to beat) | 32.2% | 60.8% | 77.9% |
| Damped log-trend | 20.5% | 24.3% | **25.1%** |
| LightGBM + spatial feature (production) | 20.1% | 29.2% | 38.0% |
| Hierarchical | 20.1% | 25.3% | 28.4% |
| Logistic adoption curve | **17.8%** | **22.1%** | 25.7% |
| Ensemble | 19.1% | 23.7% | 26.5% |

The production model is picked automatically on target years up to 2021 only. It won that window but not the later test years, where the logistic curve is best; this is reported rather than re-tuned. Its 80% intervals cover only 54-65% of outcomes, because the end of the federal purchase subsidy in 2024 never appears in a calibration window.

**Retrospective validation** (rank with data up to 2019, 2020 or 2021, flag the top 15, check whether their capacity grew faster than 60% of districts over the next three years):

| Ranking | Hit rate | 95% CI |
|---|---|---|
| kW per EV (baseline B) | **75.6%** | 53-96% |
| EVs per charger (baseline A) | 64.4% | 40-87% |
| ChargeGap main score | 53.3% | 27-78% |
| Random | 39.7% | 20-60% |

**The main score does not beat the simple baselines on this sample**: 6.3 points behind EVs-per-charger (95% CI −28.9 to +13.3). Its absolute-gap term favours large cities, while the outcome rewards fast relative growth. Other findings: rankings are robust to the weights (median top-20 overlap 90% over 243 settings); rural and urban districts get the same mean rank; the ranking agrees moderately with an EU AFIR-based ranking (Spearman 0.50); and the worst forecasts come from the 2024 subsidy change, fleet purchases, a data error and S-curve slow-downs.

**Budget:** the next 100 fast chargers are spread over 40 districts (most go to Berlin, Bremen and Region Hannover), adding 15 MW for €12 M under the stated cost assumptions. See [docs/decision_brief.md](docs/decision_brief.md) and [docs/model_card.md](docs/model_card.md).

For a phase-by-phase technical explanation (formulas, algorithms, design choices and results), read [docs/technical_walkthrough.md](docs/technical_walkthrough.md).

## Architecture

```mermaid
flowchart LR
    A[raw or sample CSVs] --> B[ingest + Pandera validation + drift check]
    B --> C[harmonize district codes]
    C --> D[master tables]
    D --> E[features: housing, commuting, corridors, spatial, lags]
    E --> F[8 forecast models + intervals + model selection]
    F --> G[public-charging demand]
    G --> H[AC and DC gap scores + rank stability]
    H --> I[siting and scenarios]
    H --> J[evaluation: retrospective, sensitivity, bias, AFIR, errors]
    I --> K[(data/artifacts)]
    J --> K
    K --> L[Streamlit dashboard]
    K --> M[FastAPI]
```

The offline pipeline writes small parquet and JSON files to `data/artifacts/`; the dashboard and API only read them, so the app opens fast. Experiments are tracked in MLflow (local SQLite).

## Project structure

```
ChargeGap-Germany/
├── config/              config.yaml (paths, years, splits, model settings), districts.yaml (boundary changes), weights.yaml
├── data/
│   ├── sample/          synthetic sample in the real sources' layouts (committed)
│   ├── raw/             your own downloads (git-ignored)
│   ├── interim/         validated master tables (git-ignored)
│   ├── processed/       features, backtests, forecast draws (git-ignored)
│   ├── labelled/        known events for error analysis, drift reference profile (committed)
│   └── artifacts/       small files the app reads (committed)
├── src/chargegap/
│   ├── ingestion/       loaders, Pandera schemas, drift checks
│   ├── harmonize/       district code mapping and coverage checks
│   ├── features/        housing, commuting, corridors, spatial, lag and growth features
│   ├── forecasting/     baselines, LightGBM, hierarchical, logistic adoption curve, ensemble, intervals, backtest
│   ├── scoring/         public demand, AC/DC gap score, rank stability, drivers
│   ├── optimization/    budget siting and scenario engine
│   ├── evaluation/      metrics, retrospective validation, sensitivity, bias, AFIR benchmark, error analysis
│   ├── reporting/       fact-checked district briefs and PDF reports
│   └── utils/           config, paths, logging, MLflow tracking
├── pipelines/           run_ingestion ... run_evaluation, run_all, Prefect flow
├── app/                 streamlit_app.py, app_pages/, components/
├── api/                 FastAPI service
├── notebooks/           01_eda ... 05_error_analysis (executed)
├── docs/                model card, data sheet, decision brief, screenshots
├── reports/             generated results
├── tests/               ingestion, boundaries, leakage, forecasting, scoring, API
├── scripts/             sample data and notebook generators
├── .github/workflows/   ci.yml, refresh.yml
├── Dockerfile, dvc.yaml, pyproject.toml, requirements.txt, requirements-dev.txt
```

## Using real data

1. Download the sources listed in [docs/data_sheet.md](docs/data_sheet.md) and convert each to the CSV layout described there, saving into `data/raw/` with the same file names as `data/sample/`.
2. Set `data_source: raw` in `config/config.yaml`.
3. Add any district code changes for your years to `config/districts.yaml`.
4. Run `python pipelines/run_all.py`. The first run stores a drift reference profile; later runs stop if a new download looks very different (set `drift.update_reference: true` once to accept it).

## Tests, CI, Docker and API

- **Tests:** `pytest` runs 25 tests covering date parsing, AC/DC classification, cleaning, validation, boundary mapping, time leakage (forecasts do not change when future rows are removed or poisoned), forecasting, scoring, siting, the brief fact check, drift checks and the API.
- **CI:** `.github/workflows/ci.yml` runs ruff, mypy, the full pipeline, pytest and a dependency security scan on every push. `refresh.yml` rebuilds everything monthly and commits refreshed artifacts; drift checks fail the run on suspicious downloads.
- **Docker** (dashboard only, runtime dependencies only):

  ```bash
  docker build -t chargegap .
  docker run -p 8501:8501 chargegap
  ```

- **API:**

  ```bash
  uvicorn api.main:app --reload
  ```

  Endpoints: `/health`, `/ranking?year=2026&top=20`, `/districts/{district_id}`, `/budget`. Interactive docs at http://127.0.0.1:8000/docs.
- **DVC:** `dvc.yaml` describes the stages; with DVC installed, `dvc repro` reruns only what changed.

## Deploying a live link

1. Sign in at https://share.streamlit.io with the GitHub account that owns this repository.
2. Click **Create app**, choose this repository, branch `main`, main file `app/streamlit_app.py`.
3. Deploy. Streamlit Community Cloud installs `requirements.txt` and reads the committed artifacts, so no pipeline run is needed.

## Limitations

- Results shown here come from synthetic data and are not statements about real districts.
- The tool measures charging **availability, not utilization**, and does not assess grid capacity, land or permits.
- Retrospective validation measures where capacity was built, which also reflects subsidies and operator strategy.
- Census housing data is older than registration data.
- It is not investment, planning or legal advice.

## Author

**Dhakshitha Mohan Rao** · https://github.com/dhakshithamohanrao

Licensed under the MIT License (see [LICENSE](LICENSE)).
