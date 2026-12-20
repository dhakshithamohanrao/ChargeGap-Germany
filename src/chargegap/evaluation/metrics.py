"""Forecast and ranking metrics."""

from __future__ import annotations

import numpy as np
import pandas as pd


def mae(y, yhat) -> float:
    return float(np.mean(np.abs(np.asarray(y) - np.asarray(yhat))))


def wape(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.sum(np.abs(y - yhat)) / np.sum(np.abs(y)))


def mape(y, yhat) -> float:
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    m = y != 0
    return float(np.mean(np.abs((y[m] - yhat[m]) / y[m])))


def coverage(y, lo, hi) -> float:
    y = np.asarray(y)
    return float(np.mean((y >= np.asarray(lo)) & (y <= np.asarray(hi))))


def forecast_table(bt: pd.DataFrame) -> pd.DataFrame:
    """One row per model and horizon: WAPE, MAPE, MAE, and interval coverage where available."""
    rows = []
    for (model, h), d in bt.groupby(["model", "horizon"]):
        r = {
            "model": model,
            "horizon": int(h),
            "n": len(d),
            "wape": wape(d.actual, d.q50),
            "mape": mape(d.actual, d.q50),
            "mae": mae(d.actual, d.q50),
        }
        if "q10" in d and d["q10"].notna().all():
            r["cov80"] = coverage(d.actual, d.q10, d.q90)
            r["cov90"] = coverage(d.actual, d.q05, d.q95)
        rows.append(r)
    return pd.DataFrame(rows).sort_values(["horizon", "wape"])


def bootstrap_ci(values, stat=np.mean, n: int = 2000, seed: int = 42, alpha: float = 0.05) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    v = np.asarray(values)
    if len(v) == 0:
        return (np.nan, np.nan)
    boots = [stat(rng.choice(v, len(v), replace=True)) for _ in range(n)]
    return float(np.quantile(boots, alpha / 2)), float(np.quantile(boots, 1 - alpha / 2))
