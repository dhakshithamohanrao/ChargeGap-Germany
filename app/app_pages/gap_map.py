import pydeck as pdk
import streamlit as st
from components.data_access import footer, parquet

st.title("Gap map", anchor=False)
scores = parquet("gap_scores")
with st.container(horizontal=True, vertical_alignment="bottom"):
    year = st.segmented_control("Year", sorted(scores["year"].unique()), default=2026, key="map_year")
    kind = st.segmented_control("Gap", ["Combined", "AC", "DC"], default="Combined", key="map_kind")
year = year or 2026
col = {"Combined": "gap_score", "AC": "gap_ac", "DC": "gap_dc"}[kind or "Combined"]
d = scores[scores["year"] == year].copy()

v = d[col]
t = ((v - v.min()) / (v.max() - v.min())).fillna(0)
d["r"] = (40 + 215 * t).astype(int)
d["g"] = (170 - 120 * t).astype(int)
d["b"] = (120 - 90 * t).astype(int)
d["radius"] = 6000 + 14000 * (d["req_ac_kw"] + d["req_dc_kw"]).rank(pct=True)
d["value"] = v.round(2)

layer = pdk.Layer(
    "ScatterplotLayer",
    d,
    get_position=["lon", "lat"],
    get_fill_color=["r", "g", "b", 200],
    get_radius="radius",
    pickable=True,
    stroked=True,
    get_line_color=[255, 255, 255],
    line_width_min_pixels=1,
)
st.pydeck_chart(
    pdk.Deck(
        layers=[layer],
        initial_view_state=pdk.ViewState(latitude=51.2, longitude=10.4, zoom=5.1),
        tooltip={"text": "{name} ({state})\nRank {rank}\nScore {value}\nIn top 20: {rank_stability}"},
    ),
    height=620,
    alt=f"Map of German districts coloured by {kind} gap score in {year}; red means a larger gap",
)
st.caption(
    "Circle colour: green = small gap, red = large gap. Circle size: required public capacity. "
    "Positions are district centroids (approximate)."
)
footer()
