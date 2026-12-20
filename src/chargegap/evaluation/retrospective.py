"""Retrospective validation: rank with data up to a cut-off, then check where capacity was built.

A district is a *hit* if its public charging capacity (kW) grew faster in the following
`window` years than the `hit_quantile` share of all districts. With hit_quantile=0.6 a
random ranking hits 40% of the time on average.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from chargegap.evaluation.metrics import bootstrap_ci
from chargegap.forecasting.backtest import point_forecasts
from chargegap.scoring.context import context_at, with_forecast
from chargegap.scoring.demand import MAIN, METHOD1, METHOD2, Method
from chargegap.scoring.gap_score import baseline_rankings, gap_scores

VARIANTS: dict[str, tuple[Method | None, str]] = {
    "baseline_a_evs_per_charger": (None, "a"),
    "baseline_b_kw_per_ev": (None, "b"),
    "method1_raw_ev": (METHOD1, "gbm"),
    "method2_housing": (METHOD2, "gbm"),
    "method3_main": (MAIN, "gbm"),
    "ablation_no_housing": (Method(False, True, True, True), "gbm"),
    "ablation_no_commuting": (Method(True, False, True, True), "gbm"),
    "ablation_no_corridor": (Method(True, True, False, True), "gbm"),
    "ablation_no_ac_dc_split": (Method(True, True, True, False), "gbm"),
    "ablation_naive_forecast": (MAIN, "naive"),
}


def capacity_outcome(feat: pd.DataFrame, cutoff: int, window: int, hit_quantile: float) -> pd.DataFrame:
    end = min(cutoff + window, int(feat["year"].max()))
    kw = feat.assign(kw=feat["ac_kw"] + feat["dc_kw"]).pivot(index="district_id", columns="year", values="kw")
    added = kw[end] - kw[cutoff]
    rel = added / kw[cutoff].clip(lower=50)
    thr = rel.quantile(hit_quantile)
    return pd.DataFrame(
        {"district_id": rel.index, "capacity_added_kw": added.values, "relative_growth": rel.values, "hit": (rel >= thr).values}
    )


def rankings_at(feat: pd.DataFrame, cutoff: int, cfg: dict, weights: dict, horizon: int = 2) -> dict[str, pd.Series]:
    """Every variant's rank (1 = biggest gap) using data <= cutoff only."""
    past = feat[feat["year"] <= cutoff]
    ctx = context_at(past, cutoff)
    year = cutoff + horizon
    pts = point_forecasts(past, cutoff, [horizon], cfg)
    main = cfg["forecasting"].get("main_model_resolved", "gbm")
    fcs = {"gbm": pts[main], "naive": pts["naive"]}
    out = {}
    base_ctx = with_forecast(ctx, fcs["naive"], year)  # ev = today's stock for baselines
    bl = baseline_rankings(base_ctx).set_index("district_id")
    for name, (method, src) in VARIANTS.items():
        if method is None:
            out[name] = bl[f"baseline_{src}_rank"]
        else:
            s = gap_scores(with_forecast(ctx, fcs[src], year), weights, cfg["demand"], method)
            out[name] = s.set_index("district_id")["rank"]
    return out


def retrospective(feat: pd.DataFrame, cfg: dict, weights: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Returns (per-district backtest rows, summary per variant and cut-off)."""
    sp = cfg["splits"]
    k, rng = sp["retro_top_k"], np.random.default_rng(cfg["seed"])
    rows, summary = [], []
    for c in sp["retro_cutoffs"]:
        outcome = capacity_outcome(feat, c, sp["retro_window"], sp["retro_hit_quantile"]).set_index("district_id")
        ranks = rankings_at(feat, c, cfg, weights)
        for name, r in ranks.items():
            d = outcome.join(r.rename("rank"))
            d["flagged"] = d["rank"] <= k
            hits = d.loc[d["flagged"], "hit"].astype(float).to_numpy()
            lo, hi = bootstrap_ci(hits, seed=cfg["seed"])
            summary.append({"variant": name, "cutoff": c, "top_k": k, "hit_rate": hits.mean(), "ci_low": lo, "ci_high": hi})
            if name == "method3_main":
                rows.append(d.reset_index().assign(cutoff=c))
        # random ranking: expected hit rate over many shuffles
        rand = [outcome["hit"].to_numpy()[rng.permutation(len(outcome))[:k]].mean() for _ in range(2000)]
        summary.append(
            {
                "variant": "random",
                "cutoff": c,
                "top_k": k,
                "hit_rate": float(np.mean(rand)),
                "ci_low": float(np.quantile(rand, 0.025)),
                "ci_high": float(np.quantile(rand, 0.975)),
            }
        )
    bt = pd.concat(rows, ignore_index=True)[["district_id", "cutoff", "rank", "flagged", "capacity_added_kw", "relative_growth", "hit"]]
    return bt, pd.DataFrame(summary)


def paired_difference(
    summary_rows: pd.DataFrame,
    feat: pd.DataFrame,
    cfg: dict,
    weights: dict,
    a: str = "method3_main",
    b: str = "baseline_a_evs_per_charger",
    n: int = 2000,
) -> dict:
    """Bootstrap the hit-rate difference a - b pooled over cut-offs (resampling districts)."""
    sp = cfg["splits"]
    k = sp["retro_top_k"]
    rng = np.random.default_rng(cfg["seed"])
    pooled = []
    for c in sp["retro_cutoffs"]:
        outcome = capacity_outcome(feat, c, sp["retro_window"], sp["retro_hit_quantile"]).set_index("district_id")
        ranks = rankings_at(feat, c, cfg, weights)
        pooled.append(outcome.join(ranks[a].rename("ra")).join(ranks[b].rename("rb")))
    diff_list: list[float] = []
    for _ in range(n):
        ds = []
        for d in pooled:
            s = d.sample(len(d), replace=True, random_state=int(rng.integers(1_000_000_000)))
            ta = s.nsmallest(k, "ra")["hit"].mean()
            tb = s.nsmallest(k, "rb")["hit"].mean()
            ds.append(ta - tb)
        diff_list.append(float(np.mean(ds)))
    diffs = np.array(diff_list)
    return {
        "a": a,
        "b": b,
        "mean_diff": float(diffs.mean()),
        "ci_low": float(np.quantile(diffs, 0.025)),
        "ci_high": float(np.quantile(diffs, 0.975)),
        "p_value_a_not_better": float(np.mean(diffs <= 0)),
    }
