"""Stage 5: rolling-origin backtest of all models, then the production forecast.

python pipelines/run_forecast.py
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import pandas as pd

from chargegap.evaluation.metrics import forecast_table
import json

from chargegap.forecasting.backtest import forecast_all, rolling_backtest, select_model
from chargegap.utils.config import load_config
from chargegap.utils.logger import get_logger
from chargegap.utils.paths import path
from chargegap.utils.tracking import mlflow_run

log = get_logger("pipeline.forecast")


def main():
    cfg = load_config()
    processed, artifacts, reports = path(cfg, "processed"), path(cfg, "artifacts"), path(cfg, "reports")
    feat = pd.read_parquet(processed / "features.parquet")
    last = cfg["years"]["last_observed"]
    horizons = [y - last for y in cfg["years"]["forecast"]]

    log.info("rolling-origin backtest over cut-offs %s", cfg["splits"]["backtest_cutoffs"])
    bt = rolling_backtest(feat, cfg["splits"]["backtest_cutoffs"], [1, 2, 3], cfg)
    bt.to_parquet(processed / "forecast_backtest.parquet", index=False)
    table = forecast_table(bt)
    table.to_csv(reports / "forecast_comparison.csv", index=False)
    table.to_parquet(artifacts / "forecast_metrics.parquet", index=False)
    log.info("model comparison (lower WAPE is better):\n%s", table.round(3).to_string(index=False))

    for model, d in table.groupby("model"):
        with mlflow_run(cfg, "forecasting", f"backtest-{model}") as run:
            run.log_params({"model": model, "cutoffs": cfg["splits"]["backtest_cutoffs"]})
            for r in d.itertuples():
                run.log_metrics(
                    {
                        "wape": r.wape,
                        "mape": r.mape,
                        "mae": r.mae,
                        **({"cov80": r.cov80, "cov90": r.cov90} if hasattr(r, "cov80") and r.cov80 == r.cov80 else {}),
                    },
                    step=int(r.horizon),
                )

    choice = cfg["forecasting"].get("main_model", "auto")
    sel_table = None
    if choice == "auto":
        choice, sel_table = select_model(bt, cfg["splits"]["train_end"])
        log.info(
            "model selection on target years <= %d (test years untouched):\n%s",
            cfg["splits"]["train_end"],
            sel_table.round(3).to_string(index=False),
        )
    log.info("production model: %s", choice)
    (artifacts / "model_selection.json").write_text(
        json.dumps(
            {
                "main_model": choice,
                "selection_window_end": cfg["splits"]["train_end"],
                "table": sel_table.to_dict("records") if sel_table is not None else None,
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    log.info("production forecast from cut-off %d for %s", last, cfg["years"]["forecast"])
    fcs = forecast_all(feat, last, horizons, cfg)
    main_fc = fcs[choice].assign(model=choice)
    main_fc.to_parquet(artifacts / "forecasts.parquet", index=False)
    fcs[f"_draws_{choice}"].to_parquet(processed / "forecast_draws.parquet", index=False)
    log.info("wrote forecasts.parquet (%d rows) with q05/q10/q50/q90/q95", len(main_fc))
    return table


if __name__ == "__main__":
    main()
