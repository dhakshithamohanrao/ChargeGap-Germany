"""Assemble the district-year feature table. Every feature for year t uses data <= t only."""

from __future__ import annotations

import numpy as np
import pandas as pd

from chargegap.features.commuting import commuter_features
from chargegap.features.corridors import corridor_features
from chargegap.features.housing import housing_features
from chargegap.features.spatial import spatial_lag

MODEL_FEATURES = [
    "log_ev",
    "ev_share",
    "growth_1",
    "growth_2",
    "growth_3",
    "income_k",
    "apartment_share",
    "net_commuter_ratio",
    "corridor_index",
    "chargers_per_1k_ev",
    "dc_kw_share",
    "years_since_first",
]
SPATIAL_FEATURES = MODEL_FEATURES + ["spatial_growth_1"]


def ev_frame(regs: pd.DataFrame, phev_weight: float = 0.5) -> pd.DataFrame:
    df = regs.rename(columns={"period": "year"}).copy()
    df["ev"] = df["bev_count"] + df["phev_count"]
    df["ev_equiv"] = df["bev_count"] + phev_weight * df["phev_count"]
    return df.sort_values(["district_id", "year"]).reset_index(drop=True)


def add_lag_features(df: pd.DataFrame) -> pd.DataFrame:
    """Growth and lag features computed per district from past values only."""
    df = df.sort_values(["district_id", "year"]).copy()
    g = df.groupby("district_id")["ev"]
    df["log_ev"] = np.log1p(df["ev"])
    df["lag_ev_1"] = g.shift(1)
    df["growth_1"] = np.log(df["ev"] / df["lag_ev_1"])
    df["growth_2"] = df.groupby("district_id")["growth_1"].shift(1)
    df["growth_3"] = df.groupby("district_id")["growth_1"].shift(2)
    df["ev_share"] = df["ev"] / df["total_vehicles"]
    first = df.groupby("district_id")["year"].transform("min")
    df["years_since_first"] = df["year"] - first
    return df


def build_features(regs, demo, com, tr, supply, phev_weight: float = 0.5, districts: pd.DataFrame | None = None) -> pd.DataFrame:
    ev = add_lag_features(ev_frame(regs, phev_weight))
    h = housing_features(demo)
    c = commuter_features(com, demo)
    k = corridor_features(tr)
    df = (
        ev.merge(h, on=["district_id", "year"], how="left")
        .merge(c, on=["district_id", "year"], how="left")
        .merge(k, on=["district_id", "year"], how="left")
        .merge(supply, on=["district_id", "year"], how="left")
    )
    df["income_k"] = df["income"] / 1000
    total_kw = df["ac_kw"] + df["dc_kw"]
    df["chargers_per_1k_ev"] = (df["ac_points"] + df["dc_points"]) / (df["ev"] / 1000).clip(lower=1)
    df["dc_kw_share"] = np.where(total_kw > 0, df["dc_kw"] / total_kw.where(total_kw > 0, 1), 0.0)
    if districts is not None:
        df["spatial_growth_1"] = spatial_lag(df, districts).to_numpy()
    # target for the 1-step model: next year's log growth (NaN in the last observed year)
    df["target_growth"] = df.groupby("district_id")["growth_1"].shift(-1)
    return df.reset_index(drop=True)
