"""Commuter features: people charge where they work and park, not only at home."""

from __future__ import annotations

import pandas as pd


def commuter_features(com: pd.DataFrame, demo: pd.DataFrame) -> pd.DataFrame:
    df = com.merge(demo[["district_id", "year", "population"]], on=["district_id", "year"])
    df["net_commuters"] = df["in_commuters"] - df["out_commuters"]
    df["net_commuter_ratio"] = df["net_commuters"] / df["population"]
    df["commuter_volume_ratio"] = (df["in_commuters"] + df["out_commuters"]) / df["population"]
    return df[["district_id", "year", "in_commuters", "out_commuters", "net_commuter_ratio", "commuter_volume_ratio"]]
