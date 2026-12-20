"""Corridor features: motorway through-traffic drives fast-charging need."""

from __future__ import annotations

import numpy as np
import pandas as pd


def corridor_features(tr: pd.DataFrame) -> pd.DataFrame:
    df = tr.copy()
    # vehicle-km per day on motorways, in millions; log-scaled and normalised to 0-1
    vkm = df["motorway_km"] * df["avg_daily_traffic"] / 1e6
    df["corridor_vkm_m"] = vkm
    df["corridor_index"] = np.log1p(vkm) / np.log1p(vkm).max()
    return df[["district_id", "year", "motorway_km", "avg_daily_traffic", "corridor_vkm_m", "corridor_index"]]
