import streamlit as st
from components.data_access import footer, parquet

st.title("Ranking", anchor=False)
scores = parquet("gap_scores")
with st.container(horizontal=True, vertical_alignment="bottom"):
    year = st.segmented_control("Year", sorted(scores["year"].unique()), default=2026, key="rank_year") or 2026
    states = st.multiselect("States", sorted(scores["state"].unique()), key="rank_states", placeholder="All states")
d = scores[scores["year"] == year].sort_values("rank")
if states:
    d = d[d["state"].isin(states)]
d = d.assign(rank_range=d["rank_q10"].round().astype(int).astype(str) + " to " + d["rank_q90"].round().astype(int).astype(str))
st.dataframe(
    d[
        [
            "rank",
            "name",
            "state",
            "district_type",
            "gap_score",
            "gap_ac",
            "gap_dc",
            "rank_stability",
            "rank_range",
            "baseline_a_rank",
            "top_drivers",
        ]
    ],
    hide_index=True,
    height=640,
    column_config={
        "rank": "Rank",
        "name": "District",
        "state": "State",
        "district_type": "Type",
        "gap_score": st.column_config.NumberColumn("Gap score", format="%.2f"),
        "gap_ac": st.column_config.NumberColumn("AC gap", format="%.2f"),
        "gap_dc": st.column_config.NumberColumn("DC gap", format="%.2f"),
        "rank_stability": st.column_config.ProgressColumn("Rank stability (top 20)", format="percent", min_value=0.0, max_value=1.0),
        "rank_range": "Rank range (80%)",
        "baseline_a_rank": st.column_config.NumberColumn("EVs-per-charger rank", help="Baseline A, for comparison"),
        "top_drivers": "Top drivers",
    },
    alt=f"All districts ranked by public charging gap in {year}",
)
st.caption(
    "Rank stability is the share of 400 forecast draws in which the district stays in the top 20. "
    "Rank range is the 10th to 90th percentile rank across those draws."
)
footer()
