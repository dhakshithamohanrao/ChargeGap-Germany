import streamlit as st
from components.data_access import footer, json_artifact, parquet

st.title("Forecast and backtest", anchor=False)
st.caption("Everything here was computed with past-only data. Failures are shown, not hidden.")

tab = (
    st.segmented_control(
        "Section",
        ["Forecast accuracy", "Retrospective validation", "Sensitivity and bias", "External benchmark", "Worst forecasts"],
        default="Forecast accuracy",
        key="bt_section",
    )
    or "Forecast accuracy"
)

if tab == "Forecast accuracy":
    m = parquet("forecast_metrics")
    wide = m.pivot(index="horizon", columns="model", values="wape").reset_index().assign(horizon=lambda x: "h=" + x["horizon"].astype(str))
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"trigger": "axis", "valueFormatter": "percent"},
            "dataset": {"source": wide},
            "xAxis": {"type": "category"},
            "yAxis": {"axisLabel": {"formatter": "percent"}},
            "series": [{"type": "bar", "name": c, "encode": {"x": "horizon", "y": c}} for c in wide.columns[1:]],
        },
        alt="Forecast error (WAPE) by model and horizon; lower is better",
    )
    st.dataframe(
        m,
        hide_index=True,
        column_config={
            "wape": st.column_config.NumberColumn("WAPE", format="percent"),
            "mape": st.column_config.NumberColumn("MAPE", format="percent"),
            "mae": st.column_config.NumberColumn("MAE", format="%,.0f"),
            "cov80": st.column_config.NumberColumn("80% interval coverage", format="percent"),
            "cov90": st.column_config.NumberColumn("90% interval coverage", format="percent"),
        },
        alt="Forecast metrics per model and horizon",
    )
    sel = json_artifact("model_selection")
    best = m.loc[m.groupby("horizon")["wape"].idxmin()]
    main = m[m["model"] == sel["main_model"]]
    st.info(
        f"The production model **{sel['main_model']}** was chosen on target years up to {sel['selection_window_end']} only. "
        f"On the later test years the best models by horizon are: "
        + ", ".join(f"{r.horizon} year(s): {r.model} ({r.wape:.0%} WAPE)" for r in best.itertuples())
        + f". The production model's 80% intervals cover {main['cov80'].mean():.0%} of outcomes on average "
        "(nominal 80%): the 2024 subsidy shock was not in any calibration year.",
        title="Honest reading",
    )

elif tab == "Retrospective validation":
    p = parquet("retrospective_pooled")
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "valueFormatter": "percent"},
            "dataset": {"source": p.sort_values("hit_rate")},
            "grid": {"left": 190},
            "xAxis": {"type": "value", "max": 1, "axisLabel": {"formatter": "percent"}},
            "yAxis": {"type": "category"},
            "series": [{"type": "bar", "encode": {"y": "variant", "x": "hit_rate"}}],
        },
        height=60 + 22 * len(p),
        alt="Share of top-15 flagged districts that later gained capacity, by method",
    )
    t = json_artifact("evaluation_summary")["main_vs_baseline_a"]
    st.warning(
        f"On this sample the main method does **not** beat the simple baselines. Difference to EVs-per-charger: "
        f"{t['mean_diff']:+.0%} (95% CI {t['ci_low']:+.0%} to {t['ci_high']:+.0%}). The absolute-gap term favours "
        "large cities, while the outcome rewards fast relative growth. Weights were not re-tuned on these test cut-offs.",
        title="Result: main score does not beat the baseline",
    )
    bt = parquet("backtest")
    st.dataframe(
        bt[bt["flagged"]].sort_values(["cutoff", "rank"]),
        hide_index=True,
        alt="Flagged districts per cut-off and whether they later gained capacity",
    )

elif tab == "Sensitivity and bias":
    sens = json_artifact("evaluation_summary")["sensitivity"]
    with st.container(horizontal=True):
        st.metric("Weight settings tested", sens["settings"], border=True)
        st.metric("Median rank correlation", f"{sens['spearman_median']:.2f}", border=True)
        st.metric("Median top-20 overlap", f"{sens['top_overlap_median']:.0%}", border=True)
    st.markdown("**Bias check: urban vs rural and thin-data districts**")
    st.dataframe(
        parquet("bias"),
        hide_index=True,
        column_config={
            "share_in_top": st.column_config.NumberColumn("Share in top 20", format="percent"),
            "expected_share": st.column_config.NumberColumn("Expected share", format="percent"),
            "forecast_mape_h1": st.column_config.NumberColumn("Forecast MAPE (1y)", format="percent"),
            "forecast_bias_h1": st.column_config.NumberColumn("Forecast bias (1y)", format="percent"),
        },
        alt="Ranking and forecast error by district group",
    )

elif tab == "External benchmark":
    b = json_artifact("evaluation_summary")["afir_benchmark"]
    with st.container(horizontal=True):
        st.metric("Rank correlation with AFIR", f"{b['spearman_rank_correlation']:.2f}", border=True)
        st.metric("Top-20 overlap", f"{b['top_overlap']:.0%}", border=True)
        st.metric("Districts meeting AFIR", b["districts_meeting_afir"], border=True)
    st.markdown(
        "The EU Alternative Fuels Infrastructure Regulation asks for 1.3 kW of public charging per BEV and 0.8 kW per PHEV. "
        f"For this sample that means **{b['national_afir_required_mw']:,.0f} MW**, against **{b['national_chargegap_required_mw']:,.0f} MW** "
        f"by ChargeGap's demand estimate and **{b['national_existing_mw']:,.0f} MW** installed. AFIR is a flat rule per vehicle, so it "
        "disagrees with ChargeGap where housing, commuting or motorway traffic change the public need."
    )
    st.dataframe(
        parquet("benchmark_afir")
        .merge(parquet("gap_scores")[["district_id", "name"]].drop_duplicates(), on="district_id")
        .sort_values("rank"),
        hide_index=True,
        alt="ChargeGap rank next to the AFIR-based rank per district",
    )

else:
    st.dataframe(
        parquet("error_analysis"),
        hide_index=True,
        height=600,
        column_config={
            "pct_error": st.column_config.NumberColumn("Error", format="percent"),
            "actual": st.column_config.NumberColumn("Actual EVs", format="%,d"),
            "q50": st.column_config.NumberColumn("Forecast", format="%,.0f"),
        },
        alt="Worst forecasts with their named cause",
    )
footer()
