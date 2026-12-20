import streamlit as st
from components.data_access import artifacts_ready, footer, json_artifact, parquet

st.title("ChargeGap Germany", anchor=False)
st.caption("Where is public EV charging falling behind future demand, and where do new chargers help most?")

if not artifacts_ready():
    st.error("No artifacts found. Run `python pipelines/run_all.py` first.", title="Pipeline has not run")
    st.stop()

scores = parquet("gap_scores")
year = int(scores["year"].min()) + 1
s = scores[scores["year"] == year]
impact = json_artifact("budget_impact")
ev = json_artifact("evaluation_summary")
retro = {r["variant"]: r["hit_rate"] for r in ev["retrospective"]}

with st.container(horizontal=True):
    st.metric("Districts analysed", f"{s['district_id'].nunique()}", border=True)
    st.metric(
        f"Missing public capacity {year}",
        f"{(s['gap_ac_kw'].clip(lower=0) + s['gap_dc_kw'].clip(lower=0)).sum() / 1000:,.0f} MW",
        border=True,
    )
    st.metric("Next 100 chargers add", f"{impact['kw_added'] / 1000:,.1f} MW", border=True)
    st.metric(
        "Retrospective hit rate (main)",
        f"{retro['method3_main']:.0%}",
        delta=f"{retro['method3_main'] - retro['random']:+.0%} vs random",
        border=True,
    )

st.subheader("Top 10 gap districts", anchor=False)
top = s.nsmallest(10, "rank")[["rank", "name", "state", "gap_score", "rank_stability", "top_drivers"]]
st.dataframe(
    top,
    hide_index=True,
    column_config={
        "rank": st.column_config.NumberColumn("Rank"),
        "name": "District",
        "state": "State",
        "gap_score": st.column_config.ProgressColumn("Gap score", min_value=-1.0, max_value=1.0, format="%.2f"),
        "rank_stability": st.column_config.ProgressColumn(
            "In top 20 across forecast draws", format="percent", min_value=0.0, max_value=1.0
        ),
        "top_drivers": "Top drivers",
    },
    alt=f"Ten districts with the largest public charging gap in {year}",
)

with st.container(border=True):
    st.markdown(
        "**How it works.** EV stock is forecast per district with intervals. The share of that demand that needs "
        "public charging is raised where many people live in apartments, where commuters arrive and along motorway "
        "corridors. Required AC and fast DC capacity is compared with what exists, and districts are ranked by the gap. "
        "Every ranking carries a stability value, and a backtest checks whether flagged districts really gained capacity later."
    )
    st.page_link("app_pages/gap_map.py", label="Open the gap map", icon=":material/arrow_forward:")
footer()
