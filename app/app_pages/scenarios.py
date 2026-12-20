import streamlit as st
from components.data_access import footer, json_artifact, parquet  # also puts src/ on the path

from chargegap.optimization.scenarios import run_scenario
from chargegap.utils.config import load_config, load_weights

st.title("Scenarios and budget", anchor=False)
cfg, weights = load_config(), load_weights()
alloc = parquet("budget_allocation")
imp = json_artifact("budget_impact")

st.subheader("Where should the next 100 chargers go?", anchor=False)
with st.container(horizontal=True):
    st.metric("Chargers", imp["chargers"], border=True)
    st.metric("Capacity added", f"{imp['kw_added']:,.0f} kW", border=True)
    st.metric("Cost (stated assumptions)", f"€{imp['cost_eur'] / 1e6:,.1f} M", border=True)
    st.metric("Population in served districts", f"{imp['population_in_served_districts'] / 1e6:,.1f} M", border=True)
st.dataframe(
    alloc,
    hide_index=True,
    column_config={
        "kwh_served": st.column_config.NumberColumn("Yearly kWh servable", format="compact"),
        "cost_eur": st.column_config.NumberColumn("Cost", format="euro"),
    },
    alt="Budget allocation of 100 chargers by district",
)
st.caption(
    f"Greedy maximum-coverage allocation, optimal for this concave objective. Cost assumptions: "
    f"€{cfg['optimization']['cost_dc_eur']:,} per {cfg['optimization']['dc_kw']} kW DC charger, "
    f"€{cfg['optimization']['cost_ac_eur']:,} per {cfg['optimization']['ac_kw']} kW AC point."
)

st.subheader("What if?", anchor=False)
base = parquet("district_base")
base = base[base["year"] == cfg["scoring"]["score_year"]].drop(columns="year")
with st.form("scenario"):
    c1, c2, c3 = st.columns(3)
    mult = c1.slider("EV growth vs forecast", 0.5, 1.5, 1.0, 0.05, help="1.2 = 20% faster growth, for example with new incentives")
    n_dc = c2.slider("Add fast (DC) chargers", 0, 500, 100, 10)
    placement = c3.segmented_control("Placement", ["optimal", "even"], default="optimal")
    st.form_submit_button("Recompute gaps", icon=":material/refresh:")

before, after = run_scenario(
    base, weights, cfg["demand"], cfg["optimization"], ev_growth_mult=mult, add_dc=n_dc, placement=placement or "optimal"
)
gap_b = (before["gap_ac_kw"].clip(lower=0) + before["gap_dc_kw"].clip(lower=0)).sum()
gap_a = (after["gap_ac_kw"].clip(lower=0) + after["gap_dc_kw"].clip(lower=0)).sum()
top_b = set(before.nsmallest(20, "rank")["district_id"])
top_a = set(after.nsmallest(20, "rank")["district_id"])
with st.container(horizontal=True):
    st.metric("Missing capacity before", f"{gap_b / 1000:,.1f} MW", border=True)
    st.metric(
        "After new chargers", f"{gap_a / 1000:,.1f} MW", delta=f"{(gap_a - gap_b) / 1000:,.1f} MW", delta_color="inverse", border=True
    )
    st.metric("Districts leaving the top 20", len(top_b - top_a), border=True)
cmp = before[["district_id", "rank", "gap_score"]].merge(
    after[["district_id", "rank", "gap_score"]], on="district_id", suffixes=("_before", "_after")
)
cmp = cmp.merge(parquet("gap_scores")[["district_id", "name"]].drop_duplicates(), on="district_id")
cmp["change"] = cmp["gap_score_after"] - cmp["gap_score_before"]
st.dataframe(
    cmp.sort_values("change")[["name", "rank_before", "rank_after", "gap_score_before", "gap_score_after", "change"]].head(20),
    hide_index=True,
    alt="Districts whose gap changes most in this scenario",
)
footer()
