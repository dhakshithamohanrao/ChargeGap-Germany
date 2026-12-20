"""Build the per-district scoring context at a cut-off year (supply and features known then)."""

from __future__ import annotations

import pandas as pd

CONTEXT_COLS = [
    "district_id",
    "ac_kw",
    "dc_kw",
    "ac_points",
    "dc_points",
    "apartment_share",
    "net_commuter_ratio",
    "corridor_index",
    "population",
    "income",
    "ev_now",
    "equiv_ratio",
]


def context_at(feat: pd.DataFrame, cutoff: int) -> pd.DataFrame:
    c = feat[feat["year"] == cutoff].copy()
    c["ev_now"] = c["ev"]
    c["equiv_ratio"] = c["ev_equiv"] / c["ev"]
    return c[CONTEXT_COLS].reset_index(drop=True)


def with_forecast(context: pd.DataFrame, fc: pd.DataFrame, year: int) -> pd.DataFrame:
    """Join the q50 EV forecast for `year` as column `ev`."""
    f = fc[fc["year"] == year][["district_id", "q50"]].rename(columns={"q50": "ev"})
    return context.merge(f, on="district_id")
