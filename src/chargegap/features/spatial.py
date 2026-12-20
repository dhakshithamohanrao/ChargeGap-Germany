"""Spatial features: neighbouring districts inform each other (P3.2)."""

from __future__ import annotations

import numpy as np
import pandas as pd


def neighbours(districts: pd.DataFrame, k: int = 5) -> dict[str, list[str]]:
    """k nearest districts by centroid distance (equirectangular approximation)."""
    lat = np.radians(districts["lat"].to_numpy())
    lon = np.radians(districts["lon"].to_numpy())
    x = lon * np.cos(lat.mean())
    d = np.sqrt((x[:, None] - x[None, :]) ** 2 + (lat[:, None] - lat[None, :]) ** 2)
    np.fill_diagonal(d, np.inf)
    ids = districts["district_id"].to_numpy()
    return {ids[i]: list(ids[np.argsort(d[i])[:k]]) for i in range(len(ids))}


def spatial_lag(feat: pd.DataFrame, districts: pd.DataFrame, col: str = "growth_1", k: int = 5) -> pd.Series:
    """Mean of `col` over the k nearest districts in the same year (all values are <= that year)."""
    nb = neighbours(districts, k)
    piv = feat.pivot(index="year", columns="district_id", values=col)
    lag = pd.DataFrame({d: piv[nbs].mean(axis=1) for d, nbs in nb.items() if d in piv})
    long = lag.stack().rename(f"spatial_{col}").reset_index()
    long.columns = ["year", "district_id", f"spatial_{col}"]
    return feat[["district_id", "year"]].merge(long, on=["district_id", "year"], how="left")[f"spatial_{col}"]
