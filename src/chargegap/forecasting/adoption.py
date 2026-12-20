"""Adoption-curve forecasts (P3.3): a logistic S-curve per district on the EV share of all cars.

The saturation level is tied to income (richer districts are assumed to saturate higher),
which keeps fits on short histories from running away.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import curve_fit


def _logistic(t, cap, k, t0):
    return cap / (1 + np.exp(-k * (t - t0)))


def logistic_forecast(df: pd.DataFrame, cutoff: int, horizons: list[int], min_points: int = 4) -> pd.DataFrame:
    hist = df[df["year"] <= cutoff].sort_values(["district_id", "year"])
    rows = []
    inc_med = hist["income"].median() if "income" in hist else None
    for did, d in hist.groupby("district_id"):
        share = (d["ev"] / d["total_vehicles"]).to_numpy(float)
        t = d["year"].to_numpy(float)
        last = d.iloc[-1]
        cap_guess = 0.6
        if inc_med is not None:
            cap_guess = float(np.clip(0.6 * last["income"] / inc_med, 0.35, 0.85))
        try:
            if len(d) < min_points:
                raise RuntimeError
            (cap, k, t0), _ = curve_fit(
                _logistic,
                t,
                share,
                p0=[cap_guess, 0.6, cutoff + 3],
                bounds=([cap_guess * 0.7, 0.05, cutoff - 10], [cap_guess * 1.3, 2.0, cutoff + 25]),
                maxfev=5000,
            )
            fit_last = _logistic(t[-1], cap, k, t0)
            scale = share[-1] / fit_last if fit_last > 0 else 1.0  # anchor on the last observation
            for h in horizons:
                s = _logistic(cutoff + h, cap, k, t0) * scale
                rows.append({"district_id": did, "year": cutoff + h, "q50": float(s * last["total_vehicles"])})
        except (RuntimeError, ValueError):
            rows += [{"district_id": did, "year": cutoff + h, "q50": float(last["ev"])} for h in horizons]
    return pd.DataFrame(rows)


def ensemble(forecasts: list[pd.DataFrame]) -> pd.DataFrame:
    """Geometric mean of several q50 forecasts (P3.4)."""
    merged = forecasts[0][["district_id", "year"]].copy()
    logs = []
    for _i, f in enumerate(forecasts):
        m = merged.merge(f[["district_id", "year", "q50"]], on=["district_id", "year"], how="left")
        logs.append(np.log(m["q50"].clip(lower=1)).to_numpy())
    merged["q50"] = np.exp(np.nanmean(np.vstack(logs), axis=0))
    return merged
