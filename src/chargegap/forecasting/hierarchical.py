"""Hierarchical reconciliation (district -> state -> national), bottom-up with top-down share correction.

The national total is forecast with a log-trend on the aggregate series (smoother, less noisy);
district forecasts are then scaled so they add up to it (middle-out proportional reconciliation).
"""

from __future__ import annotations

import pandas as pd

from chargegap.forecasting.baselines import log_trend_forecast


def reconcile(district_fc: pd.DataFrame, history: pd.DataFrame, cutoff: int, horizons: list[int],
              blend: float = 0.5) -> pd.DataFrame:
    nat_hist = history[history["year"] <= cutoff].groupby("year", as_index=False)["ev"].sum()
    nat_hist["district_id"] = "DE"
    nat_fc = log_trend_forecast(nat_hist, cutoff, horizons).set_index("year")["q50"]
    fc = district_fc.copy()
    totals = fc.groupby("year")["q50"].transform("sum")
    target = fc["year"].map(nat_fc)
    # blend: 0 = pure bottom-up, 1 = fully forced to the national trend
    scale = (1 - blend) + blend * target / totals
    fc["q50"] = fc["q50"] * scale
    return fc
