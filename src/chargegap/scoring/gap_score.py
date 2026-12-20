"""Combine demand and supply into AC and DC gap scores, ranks and top drivers."""

from __future__ import annotations

import numpy as np
import pandas as pd

from chargegap.scoring.demand import MAIN, Method, public_demand


def _abs_scale(gap_kw: pd.Series, group: pd.Series | None) -> pd.Series:
    """Positive gap in kW scaled to 0-1 by the largest gap (within each group)."""
    pos = gap_kw.clip(lower=0)
    if group is None:
        mx = pos.max()
        return pos / mx if mx > 0 else pos * 0
    mx = pos.groupby(group).transform("max")
    return (pos / mx.where(mx > 0)).fillna(0)


def gap_scores(df: pd.DataFrame, weights: dict, demand_cfg: dict, method: Method = MAIN, group: str | None = None) -> pd.DataFrame:
    """Score every row. `group` (e.g. 'draw' or 'year') is the column inside which
    absolute gaps are scaled and ranks are computed."""
    g = weights["gap"]
    out = public_demand(df, weights, demand_cfg, method)
    grp = out[group] if group else None
    out["gap_ac_kw"] = out["req_ac_kw"] - out["ac_kw"]
    out["gap_dc_kw"] = out["req_dc_kw"] - out["dc_kw"]
    if method.split:
        out["gap_ac"] = g["w_relative"] * (out["gap_ac_kw"] / out["req_ac_kw"]).clip(-1, 1) + g["w_absolute"] * _abs_scale(
            out["gap_ac_kw"], grp
        )
        out["gap_dc"] = g["w_relative"] * (out["gap_dc_kw"] / out["req_dc_kw"]).clip(-1, 1) + g["w_absolute"] * _abs_scale(
            out["gap_dc_kw"], grp
        )
        out["gap_score"] = g["w_ac"] * out["gap_ac"] + g["w_dc"] * out["gap_dc"]
    else:  # mixed kW, the "fast and slow mixed" mistake the blueprint warns about
        req = out["req_ac_kw"] + out["req_dc_kw"]
        gap = req - out["ac_kw"] - out["dc_kw"]
        out["gap_ac"] = out["gap_dc"] = np.nan
        out["gap_score"] = g["w_relative"] * (gap / req).clip(-1, 1) + g["w_absolute"] * _abs_scale(gap, grp)
    out["rank"] = (out.groupby(group)["gap_score"] if group else out["gap_score"]).rank(ascending=False, method="first").astype(int)
    return out


DRIVERS = {
    "ev_growth": "Fast EV growth expected",
    "apartment_share": "Many apartments (little home charging)",
    "net_commuter_ratio": "Commuter inflow",
    "corridor_index": "Motorway corridor traffic",
    "low_ac_supply": "Little AC capacity per EV",
    "low_dc_supply": "Little fast (DC) capacity per EV",
}


def top_drivers(df: pd.DataFrame, k: int = 3) -> pd.Series:
    """Plain-language top drivers: features where the district is furthest above the national middle."""
    x = pd.DataFrame(
        {
            "ev_growth": df["ev"] / df["ev_now"],
            "apartment_share": df["apartment_share"],
            "net_commuter_ratio": df["net_commuter_ratio"],
            "corridor_index": df["corridor_index"],
            "low_ac_supply": -df["ac_kw"] / df["ev"],
            "low_dc_supply": -df["dc_kw"] / df["ev"],
        }
    )
    z = (x - x.median()) / x.std(ddof=0).replace(0, 1)
    return z.apply(
        lambda r: "; ".join(DRIVERS[c] for c in r.sort_values(ascending=False).index[:k] if r[c] > 0.25) or "No single dominant driver",
        axis=1,
    )


def baseline_rankings(df: pd.DataFrame) -> pd.DataFrame:
    """Baseline A: EVs per public charge point. Baseline B: kW per EV (lower = bigger gap)."""
    out = df[["district_id"]].copy()
    points = (df["ac_points"] + df["dc_points"]).clip(lower=1)
    out["baseline_a_score"] = df["ev"] / points
    out["baseline_b_score"] = -(df["ac_kw"] + df["dc_kw"]) / df["ev"].clip(lower=1)
    out["baseline_a_rank"] = out["baseline_a_score"].rank(ascending=False, method="first").astype(int)
    out["baseline_b_rank"] = out["baseline_b_score"].rank(ascending=False, method="first").astype(int)
    return out
