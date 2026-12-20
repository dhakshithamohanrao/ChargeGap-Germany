"""Stage 10: retrospective validation, baselines, ablations, sensitivity, bias and error analysis.

python pipelines/run_evaluation.py
"""

from __future__ import annotations

import copy
import json

import _bootstrap  # noqa: F401
import pandas as pd

from chargegap.evaluation.benchmark import compare as afir_compare
from chargegap.evaluation.bias import bias_check
from chargegap.evaluation.error_analysis import worst_forecasts
from chargegap.evaluation.retrospective import paired_difference, retrospective
from chargegap.evaluation.sensitivity import sensitivity
from chargegap.scoring.context import context_at, with_forecast
from chargegap.scoring.gap_score import gap_scores
from chargegap.utils.config import load_config, load_weights
from chargegap.utils.logger import get_logger
from chargegap.utils.paths import path
from chargegap.utils.tracking import mlflow_run

log = get_logger("pipeline.evaluation")


def main():
    cfg, weights = load_config(), load_weights()
    interim, processed, artifacts, reports = (path(cfg, k) for k in ("interim", "processed", "artifacts", "reports"))
    labelled = path(cfg, "labelled")
    feat = pd.read_parquet(processed / "features.parquet")
    districts = pd.read_parquet(interim / "districts.parquet")
    fc = pd.read_parquet(artifacts / "forecasts.parquet")
    fc_bt = pd.read_parquet(processed / "forecast_backtest.parquet")
    scores = pd.read_parquet(artifacts / "gap_scores.parquet")
    top_n, sy = cfg["scoring"]["top_n"], cfg["scoring"]["score_year"]
    cfg["forecasting"]["main_model_resolved"] = json.loads((artifacts / "model_selection.json").read_text())["main_model"]

    # 1. retrospective validation + baselines + ablations
    bt, summary = retrospective(feat, cfg, weights)
    bt = bt.merge(districts[["district_id", "name"]], on="district_id")
    bt.to_parquet(artifacts / "backtest.parquet", index=False)
    pooled = (
        summary.groupby("variant")
        .agg(hit_rate=("hit_rate", "mean"), ci_low=("ci_low", "mean"), ci_high=("ci_high", "mean"))
        .sort_values("hit_rate", ascending=False)
        .reset_index()
    )
    summary.to_parquet(artifacts / "retrospective_summary.parquet", index=False)
    pooled.to_parquet(artifacts / "retrospective_pooled.parquet", index=False)
    log.info(
        "retrospective hit rate (top %d, mean over cut-offs %s):\n%s",
        cfg["splits"]["retro_top_k"],
        cfg["splits"]["retro_cutoffs"],
        pooled.round(3).to_string(index=False),
    )

    log.info("bootstrap test: main method vs EVs-per-charger baseline ...")
    test = paired_difference(summary, feat, cfg, weights, n=300)
    log.info(
        "difference %.3f (95%% CI %.3f to %.3f), p(main not better) = %.3f",
        test["mean_diff"],
        test["ci_low"],
        test["ci_high"],
        test["p_value_a_not_better"],
    )

    # 1b. weight check on the validation cut-off (never on the test cut-offs)
    vrows = []
    vcfg = copy.deepcopy(cfg)
    vcfg["splits"]["retro_cutoffs"] = [cfg["splits"]["validation_cutoff"]]
    for wr in (0.4, 0.6, 0.8, 1.0):
        ww = copy.deepcopy(weights)
        ww["gap"]["w_relative"], ww["gap"]["w_absolute"] = wr, round(1 - wr, 2)
        _, vs = retrospective(feat, vcfg, ww)
        vrows.append({"w_relative": wr, "validation_hit_rate_main": float(vs.set_index("variant").loc["method3_main", "hit_rate"])})
    validation = pd.DataFrame(vrows)
    validation.to_csv(reports / "weight_validation.csv", index=False)
    log.info("weight check on validation cut-off %d:\n%s", cfg["splits"]["validation_cutoff"], validation.round(3).to_string(index=False))

    # 2. sensitivity of the current ranking to weights and assumptions
    base = with_forecast(context_at(feat, cfg["years"]["last_observed"]), fc, sy)
    per, sens = sensitivity(base, weights, cfg["demand"], top_n)
    per.to_parquet(artifacts / "sensitivity.parquet", index=False)
    log.info(
        "sensitivity over %d weight settings: Spearman median %.3f (min %.3f), top-%d overlap median %.2f (min %.2f)",
        sens["settings"],
        sens["spearman_median"],
        sens["spearman_min"],
        top_n,
        sens["top_overlap_median"],
        sens["top_overlap_min"],
    )

    # 3. bias check
    s_year = scores[scores["year"] == sy]
    bias = bias_check(s_year, districts, fc_bt, top_n, cfg["forecasting"]["main_model_resolved"])
    bias.to_parquet(artifacts / "bias.parquet", index=False)
    log.info("bias check:\n%s", bias.round(3).to_string(index=False))

    # 3b. external benchmark: EU AFIR fleet-based targets
    bench, bench_sum = afir_compare(gap_scores(base, weights, cfg["demand"]), top_n)
    bench.to_parquet(artifacts / "benchmark_afir.parquet", index=False)
    log.info(
        "AFIR benchmark: Spearman %.2f, top-%d overlap %.0f%%, %d districts already meet AFIR",
        bench_sum["spearman_rank_correlation"],
        top_n,
        100 * bench_sum["top_overlap"],
        bench_sum["districts_meeting_afir"],
    )

    # 4. error analysis
    events = pd.read_csv(labelled / "known_events.csv", dtype={"district_id": str})
    worst = worst_forecasts(fc_bt, events, districts, model=cfg["forecasting"]["main_model_resolved"])
    worst.to_parquet(artifacts / "error_analysis.parquet", index=False)
    log.info("worst forecasts by cause: %s", worst.groupby("set")["cause"].value_counts().to_dict())

    metrics = {"retrospective": pooled.to_dict("records"), "main_vs_baseline_a": test, "sensitivity": sens, "afir_benchmark": bench_sum}
    (artifacts / "evaluation_summary.json").write_text(json.dumps(metrics, indent=2, default=float), encoding="utf-8")
    write_report(reports, pooled, test, sens, bias, worst, cfg, validation, bench_sum)

    with mlflow_run(cfg, "evaluation", "retrospective") as run:
        run.log_params({"cutoffs": cfg["splits"]["retro_cutoffs"], "top_k": cfg["splits"]["retro_top_k"]})
        run.log_metrics({f"hit_{r.variant}": r.hit_rate for r in pooled.itertuples()})
        run.log_metrics(
            {
                "diff_main_vs_a": test["mean_diff"],
                "spearman_median": sens["spearman_median"],
                "afir_spearman": bench_sum["spearman_rank_correlation"],
            }
        )
        run.log_artifact(reports / "results.md")
    return pooled


def write_report(reports, pooled, test, sens, bias, worst, cfg, validation, bench_sum) -> None:
    fc_tab = pd.read_csv(reports / "forecast_comparison.csv")
    lines = [
        "# ChargeGap results (generated by pipelines/run_evaluation.py)",
        "",
        "> Computed on the synthetic sample data in `data/sample`. Numbers will differ on real data.",
        "",
        "## Forecast accuracy (rolling-origin backtest)",
        "",
        fc_tab.round(3).to_markdown(index=False),
        "",
        f"## Retrospective validation (top {cfg['splits']['retro_top_k']}, cut-offs {cfg['splits']['retro_cutoffs']})",
        "",
        pooled.round(3).to_markdown(index=False),
        "",
        f"Main method minus EVs-per-charger baseline: {test['mean_diff']:+.3f} "
        f"(95% bootstrap CI {test['ci_low']:+.3f} to {test['ci_high']:+.3f}; share of resamples where main is not better: {test['p_value_a_not_better']:.3f}).",
        "",
        f"## Weight check on the validation cut-off {cfg['splits']['validation_cutoff']}",
        "",
        "Weights are only compared on this earlier cut-off. The test cut-offs above were not used to choose them.",
        "",
        validation.round(3).to_markdown(index=False),
        "",
        "## Sensitivity",
        "",
        f"{sens['settings']} weight settings. Spearman rank correlation with the reference ranking: "
        f"median {sens['spearman_median']:.3f}, minimum {sens['spearman_min']:.3f}. Top-20 overlap: median {sens['top_overlap_median']:.2f}, minimum {sens['top_overlap_min']:.2f}.",
        "",
        "## External benchmark: EU AFIR fleet-based targets",
        "",
        f"Spearman rank correlation with an AFIR-based ranking: {bench_sum['spearman_rank_correlation']:.2f}; "
        f"top-20 overlap {bench_sum['top_overlap']:.0%}; districts already meeting AFIR: {bench_sum['districts_meeting_afir']}. "
        f"Nationally the sample needs {bench_sum['national_afir_required_mw']:,.0f} MW by AFIR vs "
        f"{bench_sum['national_chargegap_required_mw']:,.0f} MW by ChargeGap, with {bench_sum['national_existing_mw']:,.0f} MW installed. "
        "AFIR is a flat kW-per-vehicle rule, so it ignores housing, commuting and corridors; disagreement is expected "
        "where those adjustments are large.",
        "",
        "## Bias check",
        "",
        bias.round(3).to_markdown(index=False),
        "",
        "## 20 worst forecasts",
        "",
        worst.round(3).to_markdown(index=False),
        "",
    ]
    (reports / "results.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
