"""Write and execute the analysis notebooks (01_eda ... 05_error_analysis).

    python scripts/make_notebooks.py
Run the pipeline first (python pipelines/run_all.py): the notebooks read its outputs.
"""

from pathlib import Path

import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NB = ROOT / "notebooks"

SETUP = """import sys, json
from pathlib import Path
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd, numpy as np, matplotlib.pyplot as plt
pd.set_option("display.width", 160); pd.set_option("display.max_columns", 30)
I, P, A = ROOT / "data/interim", ROOT / "data/processed", ROOT / "data/artifacts"
plt.rcParams["figure.figsize"] = (10, 4)"""

NOTEBOOKS = {
    "01_eda": [
        (
            "md",
            "# 01 · Data feasibility and EDA (Phase 2)\n\nLoads the raw charger register (sample layout), checks columns, dates, power values, duplicates and missing coordinates, then compares charger growth with EV growth. Feasibility decision and district code changes are written down at the end.",
        ),
        ("code", SETUP),
        (
            "code",
            """from chargegap.utils.config import load_config
from chargegap.ingestion.common import read_csv
cfg = load_config()
raw = read_csv(cfg, "chargers")
print(raw.shape); raw.head()""",
        ),
        (
            "code",
            """checks = {
    "exact duplicate rows": int(raw.duplicated().sum()),
    "missing power_kw": int(raw["power_kw"].isna().sum()),
    "power_kw > 400": int((raw["power_kw"] > 400).sum()),
    "missing coordinates": int(raw[["lat", "lon"]].isna().any(axis=1).sum()),
    "dates after 2024": int((pd.to_datetime(raw["commissioned_date"]).dt.year > 2024).sum()),
}
pd.Series(checks, name="rows")""",
        ),
        (
            "code",
            """ch = pd.read_parquet(I / "chargers.parquet")
ch["year"] = ch["commissioned_date"].dt.year
ax = ch.pivot_table(index="year", columns="type", values="charger_id", aggfunc="count").plot.bar(stacked=True, title="New public charge points per year, AC vs DC")
ax.set_ylabel("charge points");""",
        ),
        (
            "code",
            """per_d = ch.groupby("district_id").size().sort_values(ascending=False)
per_d.head(15).plot.bar(title="Charge points per district (top 15)");""",
        ),
        (
            "code",
            """f = pd.read_parquet(P / "features.parquet")
nat = f.groupby("year")[["ev", "ac_kw", "dc_kw"]].sum()
(nat / nat.iloc[0]).plot(logy=True, title="EV stock vs public capacity, indexed to 2015 (log scale)");""",
        ),
        (
            "code",
            """import yaml
print(json.dumps(yaml.safe_load(open(ROOT / "config/districts.yaml")), indent=2, default=str))""",
        ),
        (
            "md",
            "**Feasibility decision.** District-level EV counts are available for every year 2015-2024 in the sample layout, so the plan stays at district (Landkreis) level with annual periods. On real data, KBA publishes stock by Zulassungsbezirk once a year (FZ1/FZ3); the loaders expect that layout in `data/raw/registrations.csv`. Train and test cut-offs live in `config/config.yaml` (train up to 2021, test 2022-2024, retrospective cut-offs 2019-2021, validation cut-off 2018).",
        ),
    ],
    "02_features": [
        ("md", "# 02 · Feature coverage (Phase 5)\n\nMissing values and coverage per feature, and how gaps are handled."),
        ("code", SETUP),
        (
            "code",
            """from chargegap.features.build_features import SPATIAL_FEATURES
f = pd.read_parquet(P / "features.parquet")
cov = f[SPATIAL_FEATURES].isna().groupby(f["year"]).mean().T.round(2)
cov""",
        ),
        (
            "md",
            "Growth lags are missing only in the first years of the series (by construction: they need 1-3 earlier years). LightGBM handles missing values natively; baselines and the logistic curve do not use them. No feature uses data after its own year; `tests/test_time_leakage.py` checks this.",
        ),
        (
            "code",
            """f[f["year"] == 2024][["apartment_share", "net_commuter_ratio", "corridor_index", "income_k", "growth_1"]].describe().round(3)""",
        ),
        (
            "code",
            """f[f["year"] == 2024].plot.scatter(x="apartment_share", y="chargers_per_1k_ev", title="Apartment share vs charge points per 1,000 EVs (2024)");""",
        ),
    ],
    "03_baselines": [
        ("md", "# 03 · Baselines: the number to beat (Phase 4)"),
        ("code", SETUP),
        (
            "code",
            """m = pd.read_parquet(A / "forecast_metrics.parquet")
m[m["model"].isin(["naive", "growth", "log_trend"])].round(3)""",
        ),
        (
            "code",
            """r = pd.read_parquet(A / "retrospective_pooled.parquet")
r[r["variant"].str.startswith(("baseline", "random"))].round(3)""",
        ),
        (
            "md",
            "**The backtest in two sentences.** For each cut-off year we fit every model only on data up to that year and forecast one to three years ahead, then compare with what actually happened. For the ranking, we rank districts with data up to the cut-off and check whether the flagged districts gained more charging capacity in the next three years than most others.",
        ),
    ],
    "04_forecasting": [
        ("md", "# 04 · Forecast model comparison (Phases 6 and P3)"),
        ("code", SETUP),
        (
            "code",
            """m = pd.read_parquet(A / "forecast_metrics.parquet")
m.pivot(index="model", columns="horizon", values="wape").sort_values(1).round(3)""",
        ),
        ("code", """m.pivot(index="model", columns="horizon", values="cov80").round(2)"""),
        (
            "code",
            """sel = json.load(open(A / "model_selection.json"))
print("production model:", sel["main_model"]); pd.DataFrame(sel["table"]).round(3)""",
        ),
        (
            "code",
            """fc = pd.read_parquet(A / "forecasts.parquet")
d = fc[fc["district_id"] == "11000"].set_index("year")
ax = d["q50"].plot(marker="o", title="Berlin EV forecast with 80% interval")
ax.fill_between(d.index, d["q10"], d["q90"], alpha=0.2);""",
        ),
        (
            "md",
            "**Before and after (P3).** The adoption curve (logistic) and the ensemble improve WAPE over the plain LightGBM at every horizon on the test years. The spatial feature helps LightGBM slightly. Interval coverage stays below nominal because the end of the purchase subsidy in 2024 never appears in a calibration window.",
        ),
    ],
    "05_error_analysis": [
        ("md", "# 05 · Evaluation and error analysis (Phases 8 and P1)"),
        ("code", SETUP),
        (
            "code",
            """r = pd.read_parquet(A / "retrospective_pooled.parquet")
ax = r.set_index("variant")["hit_rate"].sort_values().plot.barh(xerr=None, title="Retrospective hit rate (top 15)")
ax.axvline(r.loc[r.variant == "random", "hit_rate"].item(), ls="--", c="grey");""",
        ),
        (
            "code",
            """s = json.load(open(A / "evaluation_summary.json"))
pd.Series(s["main_vs_baseline_a"])""",
        ),
        ("code", """pd.Series(s["sensitivity"])"""),
        ("code", """pd.read_parquet(A / "bias.parquet").round(3)"""),
        (
            "code",
            """e = pd.read_parquet(A / "error_analysis.parquet")
e.groupby(["set", "cause"]).size()""",
        ),
        ("code", """e.round(3).head(40)"""),
        (
            "md",
            "**Failure causes found:** policy change (end of the federal subsidy, 2024), fleet purchases (Ingolstadt 2021, Böblingen 2022), a data error (Duisburg 2020), and S-curve slow-downs the model did not expect. The main gap score does **not** beat the simple kW-per-EV baseline on this sample: its absolute-gap term favours large cities, while the outcome measures relative capacity growth.",
        ),
    ],
}


def main() -> None:
    NB.mkdir(exist_ok=True)
    for name, cells in NOTEBOOKS.items():
        nb = nbf.v4.new_notebook()
        nb.cells = [nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src) for kind, src in cells]
        nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
        NotebookClient(nb, timeout=300, kernel_name="python3", resources={"metadata": {"path": str(NB)}}).execute()
        nbf.write(nb, NB / f"{name}.ipynb")
        print("executed", name)


if __name__ == "__main__":
    main()
