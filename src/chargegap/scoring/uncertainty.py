"""Propagate forecast uncertainty into the ranking: rank stability across sample paths."""

from __future__ import annotations

import pandas as pd

from chargegap.scoring.demand import MAIN, Method
from chargegap.scoring.gap_score import gap_scores


def rank_stability(context: pd.DataFrame, draws: pd.DataFrame, weights: dict, demand_cfg: dict,
                   top_n: int, method: Method = MAIN) -> pd.DataFrame:
    """context: one row per district (supply + features). draws: district_id, draw, ev.
    Returns per district: share of draws in the top N, and score/rank quantiles."""
    df = draws.merge(context.drop(columns=["ev"], errors="ignore"), on="district_id")
    s = gap_scores(df, weights, demand_cfg, method, group="draw")
    s["in_top"] = s["rank"] <= top_n
    agg = s.groupby("district_id").agg(
        rank_stability=("in_top", "mean"),
        score_q10=("gap_score", lambda v: v.quantile(0.1)),
        score_q90=("gap_score", lambda v: v.quantile(0.9)),
        rank_q10=("rank", lambda v: v.quantile(0.1)),
        rank_q90=("rank", lambda v: v.quantile(0.9)),
    )
    return agg.reset_index()
