"""Naive and growth-based EV forecasts: the bar every model has to beat."""

from __future__ import annotations

import numpy as np
import pandas as pd


def _history(df: pd.DataFrame, cutoff: int) -> pd.DataFrame:
    return df[df["year"] <= cutoff].sort_values(["district_id", "year"])


def naive_forecast(df: pd.DataFrame, cutoff: int, horizons: list[int]) -> pd.DataFrame:
    """EV stock stays at its last observed value."""
    last = _history(df, cutoff).groupby("district_id").tail(1)
    rows = [
        {"district_id": r.district_id, "year": cutoff + h, "q50": r.ev}
        for r in last.itertuples() for h in horizons
    ]
    return pd.DataFrame(rows)


def growth_forecast(df: pd.DataFrame, cutoff: int, horizons: list[int], window: int = 2, cap: float = 1.5) -> pd.DataFrame:
    """Last observed value times the mean recent log growth (capped)."""
    hist = _history(df, cutoff).copy()
    hist["g"] = np.log(hist["ev"] / hist.groupby("district_id")["ev"].shift(1))
    rows = []
    for did, d in hist.groupby("district_id"):
        g = d["g"].dropna().tail(window).mean()
        g = 0.0 if not np.isfinite(g) else float(np.clip(g, -0.5, np.log(1 + cap)))
        last = d["ev"].iloc[-1]
        rows += [{"district_id": did, "year": cutoff + h, "q50": last * np.exp(g * h)} for h in horizons]
    return pd.DataFrame(rows)


def log_trend_forecast(df: pd.DataFrame, cutoff: int, horizons: list[int], window: int = 4, damping: float = 0.85) -> pd.DataFrame:
    """Damped linear trend on log EVs fitted per district on the last `window` years."""
    hist = _history(df, cutoff)
    rows = []
    for did, d in hist.groupby("district_id"):
        d = d.tail(window)
        y = np.log1p(d["ev"].to_numpy(float))
        x = d["year"].to_numpy(float)
        slope = np.polyfit(x, y, 1)[0] if len(d) >= 2 else 0.0
        level = y[-1]
        for h in horizons:
            steps = sum(damping ** i for i in range(1, h + 1))
            rows.append({"district_id": did, "year": cutoff + h, "q50": float(np.expm1(level + slope * steps))})
    return pd.DataFrame(rows)


BASELINES = {"naive": naive_forecast, "growth": growth_forecast, "log_trend": log_trend_forecast}
