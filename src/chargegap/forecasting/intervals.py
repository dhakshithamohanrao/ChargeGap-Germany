"""Prediction intervals from out-of-sample one-step residuals (split-conformal style sample paths).

Residuals come from forecasting.backtest.one_step_residuals."""

from __future__ import annotations

import numpy as np
import pandas as pd



def sample_paths(point: pd.DataFrame, residuals: np.ndarray, cutoff: int, n_draws: int, seed: int) -> pd.DataFrame:
    """Turn a median path into `n_draws` paths by adding resampled one-step residuals,
    accumulated over the horizon (errors compound year after year)."""
    rng = np.random.default_rng(seed)
    point = point.sort_values(["district_id", "year"])
    out = []
    for did, d in point.groupby("district_id"):
        base = d["q50"].to_numpy()
        h = len(base)
        shocks = rng.choice(residuals, size=(n_draws, h), replace=True)
        paths = base[None, :] * np.exp(np.cumsum(shocks, axis=1))
        for j, yr in enumerate(d["year"].to_numpy()):
            out.append(pd.DataFrame({"district_id": did, "year": yr, "draw": np.arange(n_draws), "ev": paths[:, j]}))
    return pd.concat(out, ignore_index=True)


def quantiles(draws: pd.DataFrame, qs=(0.05, 0.1, 0.5, 0.9, 0.95)) -> pd.DataFrame:
    q = draws.groupby(["district_id", "year"])["ev"].quantile(list(qs)).unstack()
    q.columns = [f"q{int(round(x * 100)):02d}" for x in q.columns]
    return q.reset_index()
