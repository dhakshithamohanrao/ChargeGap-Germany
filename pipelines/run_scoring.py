"""Stage 6-9: demand estimate, AC/DC gap scores, rank stability, siting and scenarios.

python pipelines/run_scoring.py
"""

from __future__ import annotations

import json

import _bootstrap  # noqa: F401
import pandas as pd

from chargegap.optimization.scenarios import run_scenario
from chargegap.optimization.siting import allocate, apply_allocation, impact
from chargegap.scoring.context import context_at, with_forecast
from chargegap.scoring.gap_score import baseline_rankings, gap_scores, top_drivers
from chargegap.scoring.uncertainty import rank_stability
from chargegap.utils.config import load_config, load_weights
from chargegap.utils.logger import get_logger
from chargegap.utils.paths import path
from chargegap.utils.tracking import mlflow_run

log = get_logger("pipeline.scoring")


def main():
    cfg, weights = load_config(), load_weights()
    interim, processed, artifacts = path(cfg, "interim"), path(cfg, "processed"), path(cfg, "artifacts")
    feat = pd.read_parquet(processed / "features.parquet")
    fc = pd.read_parquet(artifacts / "forecasts.parquet")
    draws = pd.read_parquet(processed / "forecast_draws.parquet")
    districts = pd.read_parquet(interim / "districts.parquet")
    last, top_n = cfg["years"]["last_observed"], cfg["scoring"]["top_n"]

    ctx = context_at(feat, last)
    base_rows, all_scores = [], []
    for year in cfg["years"]["forecast"]:
        base = with_forecast(ctx, fc, year).assign(year=year)
        s = gap_scores(base, weights, cfg["demand"])
        stab = rank_stability(ctx, draws[draws["year"] == year], weights, cfg["demand"], top_n)
        s = s.merge(stab, on="district_id")
        s["top_drivers"] = top_drivers(s).to_numpy()
        s = s.merge(baseline_rankings(s), on="district_id")
        all_scores.append(s)
        base_rows.append(base)
        log.info("scored %d: top 5 = %s", year, ", ".join(s.nsmallest(5, "rank").merge(districts, on="district_id")["name"]))

    scores = pd.concat(all_scores, ignore_index=True).merge(
        districts[["district_id", "name", "state", "lat", "lon", "district_type"]], on="district_id"
    )
    keep = [
        "district_id",
        "name",
        "state",
        "lat",
        "lon",
        "district_type",
        "year",
        "ev_now",
        "ev",
        "population",
        "apartment_share",
        "net_commuter_ratio",
        "corridor_index",
        "public_share",
        "public_kwh",
        "req_ac_kw",
        "req_dc_kw",
        "ac_kw",
        "dc_kw",
        "ac_points",
        "dc_points",
        "gap_ac_kw",
        "gap_dc_kw",
        "gap_ac",
        "gap_dc",
        "gap_score",
        "rank",
        "rank_stability",
        "rank_q10",
        "rank_q90",
        "score_q10",
        "score_q90",
        "top_drivers",
        "baseline_a_rank",
        "baseline_b_rank",
    ]
    scores[keep].to_parquet(artifacts / "gap_scores.parquet", index=False)
    pd.concat(base_rows, ignore_index=True).to_parquet(artifacts / "district_base.parquet", index=False)

    # --- where should the next 100 chargers go? ---
    sy = cfg["scoring"]["score_year"]
    before = scores[scores["year"] == sy].reset_index(drop=True)
    alloc = allocate(before, cfg["optimization"], cfg["demand"])
    after = gap_scores(apply_allocation(with_forecast(ctx, fc, sy), alloc), weights, cfg["demand"])
    imp = impact(before, after, alloc, top_n)
    alloc = alloc.merge(districts[["district_id", "name", "state"]], on="district_id").sort_values("chargers", ascending=False)
    alloc = alloc[["name", "state", "district_id", "type", "chargers", "kw_added", "kwh_served", "cost_eur"]]
    alloc.to_parquet(artifacts / "budget_allocation.parquet", index=False)
    (artifacts / "budget_impact.json").write_text(json.dumps(imp, indent=2), encoding="utf-8")
    log.info(
        "budget of %d chargers -> %d districts, %.0f kW, %.1f M EUR; total gap %.0f -> %.0f kW",
        imp["chargers"],
        imp["districts_served"],
        imp["kw_added"],
        imp["cost_eur"] / 1e6,
        imp["total_gap_kw_before"],
        imp["total_gap_kw_after"],
    )

    # --- precomputed scenarios ---
    base = with_forecast(ctx, fc, sy)
    specs = {
        "S0_baseline": {},
        "S1_100_dc_optimal": {"add_dc": 100},
        "S2_100_dc_even": {"add_dc": 100, "placement": "even"},
        "S3_ev_growth_plus20": {"ev_growth_mult": 1.2},
        "S4_ev_growth_minus20": {"ev_growth_mult": 0.8},
        "S5_plus20_and_100_dc": {"ev_growth_mult": 1.2, "add_dc": 100},
    }
    ref = gap_scores(base, weights, cfg["demand"]).set_index("district_id")["gap_score"]
    rows = []
    for sid, kw in specs.items():
        _, after = run_scenario(base, weights, cfg["demand"], cfg["optimization"], **kw)
        a = after.set_index("district_id")
        rows.append(
            pd.DataFrame(
                {
                    "scenario_id": sid,
                    "district_id": a.index,
                    "gap_before": ref.reindex(a.index).values,
                    "gap_after": a["gap_score"].values,
                    "rank_after": a["rank"].values,
                    "gap_kw_after": (a["gap_ac_kw"].clip(lower=0) + a["gap_dc_kw"].clip(lower=0)).values,
                }
            )
        )
    sc = pd.concat(rows, ignore_index=True)
    sc.to_parquet(artifacts / "scenarios.parquet", index=False)
    log.info("scenarios:\n%s", sc.groupby("scenario_id")["gap_kw_after"].sum().round(0).to_string())

    with mlflow_run(cfg, "scoring", f"score-{sy}") as run:
        run.log_params({"score_year": sy, **weights["gap"], **weights["public_demand"], **cfg["demand"]})
        run.log_metrics(
            {
                "total_gap_kw": imp["total_gap_kw_before"],
                "gap_after_budget_kw": imp["total_gap_kw_after"],
                "budget_kw_added": imp["kw_added"],
            }
        )
    return scores


if __name__ == "__main__":
    main()
