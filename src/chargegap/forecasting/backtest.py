"""Model registry, rolling-origin backtest with strict past-only data, and model selection."""

from __future__ import annotations

import numpy as np
import pandas as pd

from chargegap.evaluation.metrics import wape
from chargegap.features.build_features import SPATIAL_FEATURES
from chargegap.forecasting.adoption import ensemble, logistic_forecast
from chargegap.forecasting.baselines import BASELINES
from chargegap.forecasting.gbm import gbm_forecast
from chargegap.forecasting.hierarchical import reconcile
from chargegap.forecasting.intervals import quantiles, sample_paths


def point_forecasts(past: pd.DataFrame, cutoff: int, horizons: list[int], cfg: dict) -> dict[str, pd.DataFrame]:
    """Median forecasts of every model. `past` must already be cut at `cutoff`."""
    params, seed = cfg["forecasting"]["lgbm"], cfg["seed"]
    out = {name: fn(past, cutoff, horizons) for name, fn in BASELINES.items()}
    out["gbm"] = gbm_forecast(past, cutoff, horizons, params, seed)[0].drop(columns="pred_growth")
    if "spatial_growth_1" in past and past["spatial_growth_1"].notna().any():
        out["gbm_spatial"] = gbm_forecast(past, cutoff, horizons, params, seed, SPATIAL_FEATURES)[0].drop(columns="pred_growth")
    out["hierarchical"] = reconcile(out["gbm"], past, cutoff, horizons)
    out["logistic"] = logistic_forecast(past, cutoff, horizons)
    out["ensemble"] = ensemble([out["log_trend"], out["gbm"], out["hierarchical"], out["logistic"]])
    return {k: v[["district_id", "year", "q50"]] for k, v in out.items()}


def one_step_residuals(feat: pd.DataFrame, cutoff: int, cfg: dict, n_cal: int = 3) -> dict[str, np.ndarray]:
    """Log errors of one-year-ahead forecasts for the n_cal years before the cutoff, per model,
    each made with data before that year only (split-conformal calibration set)."""
    res: dict[str, list] = {}
    first = int(feat.loc[feat["growth_1"].notna(), "year"].min())
    for c in range(max(cutoff - n_cal, first + 2), cutoff):
        past = feat[feat["year"] <= c]
        actual = feat[feat["year"] == c + 1][["district_id", "ev"]]
        for name, fc in point_forecasts(past, c, [1], cfg).items():
            m = fc.merge(actual, on="district_id")
            res.setdefault(name, []).append(np.log(m["ev"] / m["q50"].clip(lower=1)).to_numpy())
    return {k: np.concatenate(v) for k, v in res.items()}


def forecast_all(feat: pd.DataFrame, cutoff: int, horizons: list[int], cfg: dict, with_intervals: bool = True) -> dict[str, pd.DataFrame]:
    """Every model's forecast made with data <= cutoff only, with q05..q95 intervals.
    Also returns sample paths for each model under the key '_draws_<model>'."""
    past = feat[feat["year"] <= cutoff]  # nothing after the cutoff ever reaches a model
    pts = point_forecasts(past, cutoff, horizons, cfg)
    if not with_intervals:
        return pts
    res = one_step_residuals(past, cutoff, cfg)
    out = {}
    for name, fc in pts.items():
        r = res.get(name)
        if r is None or len(r) < 20:  # too little history: widen a pooled fallback
            r = np.concatenate(list(res.values())) if res else np.array([0.0])
        draws = sample_paths(fc, r[np.isfinite(r)], cutoff, cfg["forecasting"]["n_draws"], cfg["seed"])
        out[name] = fc.merge(quantiles(draws).drop(columns="q50"), on=["district_id", "year"])
        out[f"_draws_{name}"] = draws
    return out


def rolling_backtest(feat: pd.DataFrame, cutoffs: list[int], horizons: list[int], cfg: dict) -> pd.DataFrame:
    """Long table: model, cutoff, horizon, district, year, forecast, interval, actual."""
    last = int(feat["year"].max())
    rows = []
    actual = feat[["district_id", "year", "ev"]].rename(columns={"ev": "actual"})
    for c in cutoffs:
        hs = [h for h in horizons if c + h <= last]
        if not hs:
            continue
        for name, fc in forecast_all(feat, c, hs, cfg).items():
            if name.startswith("_"):
                continue
            f = fc.merge(actual, on=["district_id", "year"])
            rows.append(f.assign(model=name, cutoff=c, horizon=f["year"] - c))
    return pd.concat(rows, ignore_index=True)


def select_model(bt: pd.DataFrame, max_target_year: int, exclude: tuple = ("naive", "growth")) -> tuple[str, pd.DataFrame]:
    """Pick the production model by mean WAPE over forecasts whose target year is <= max_target_year
    (the selection window), so the later test years never influence the choice."""
    sel = bt[(bt["year"] <= max_target_year) & ~bt["model"].isin(exclude)]
    table = sel.groupby("model").apply(lambda d: wape(d["actual"], d["q50"]), include_groups=False).rename("selection_wape")
    table = table.sort_values().reset_index()
    return str(table.iloc[0]["model"]), table
