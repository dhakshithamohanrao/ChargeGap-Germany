import pandas as pd
import streamlit as st
from components.data_access import footer, parquet  # also puts src/ on the path

from chargegap.reporting.brief import district_brief, district_pdf, fact_check

st.title("District detail", anchor=False)
scores = parquet("gap_scores")
fc = parquet("forecasts")
names = scores.sort_values("rank").drop_duplicates("district_id")[["district_id", "name"]]
choice = st.selectbox("District", names["name"], key="detail_district")
did = names.loc[names["name"] == choice, "district_id"].iloc[0]
d = scores[scores["district_id"] == did].sort_values("year")
r = d[d["year"] == 2026].iloc[0]

with st.container(horizontal=True):
    st.metric("Rank 2026", int(r["rank"]), border=True)
    st.metric("In top 20 across draws", f"{r['rank_stability']:.0%}", border=True)
    st.metric("Missing AC capacity", f"{max(r['gap_ac_kw'], 0):,.0f} kW", border=True)
    st.metric("Missing DC capacity", f"{max(r['gap_dc_kw'], 0):,.0f} kW", border=True)

left, right = st.columns(2)
with left, st.container(border=True):
    st.markdown("**EV stock forecast (80% and 90% intervals)**")
    f = fc[fc["district_id"] == did].sort_values("year").assign(year=lambda x: x["year"].astype(str))
    f = f.assign(w80=f["q90"] - f["q10"], w90=f["q95"] - f["q05"])
    band = {
        "type": "line",
        "stack": None,
        "stackStrategy": "all",
        "showSymbol": False,
        "tooltip": {"show": False},
        "lineStyle": {"width": 0},
    }
    st.echarts_chart(
        {
            "dataset": {"source": f[["year", "q05", "q10", "q50", "q90", "q95", "w80", "w90"]]},
            "tooltip": {"trigger": "axis", "valueFormatter": "%,d"},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "series": [
                {**band, "name": "Forecast", "stack": "b90", "encode": {"x": "year", "y": "q05"}},
                {**band, "name": "Forecast", "stack": "b90", "encode": {"x": "year", "y": "w90"}, "areaStyle": {"opacity": 0.12}},
                {**band, "name": "Forecast", "stack": "b80", "encode": {"x": "year", "y": "q10"}},
                {**band, "name": "Forecast", "stack": "b80", "encode": {"x": "year", "y": "w80"}, "areaStyle": {"opacity": 0.22}},
                {"type": "line", "name": "Forecast", "encode": {"x": "year", "y": "q50", "tooltip": ["q90", "q50", "q10"]}},
            ],
        },
        alt=f"EV stock forecast for {choice} with 80 and 90 percent ranges",
    )
with right, st.container(border=True):
    st.markdown("**Required vs existing public capacity, 2026 (kW)**")
    cap = pd.DataFrame({"type": ["AC", "DC"], "Required": [r["req_ac_kw"], r["req_dc_kw"]], "Existing": [r["ac_kw"], r["dc_kw"]]})
    st.echarts_chart(
        {
            "legend": {},
            "tooltip": {"trigger": "axis", "valueFormatter": "%,d kW"},
            "dataset": {"source": cap},
            "xAxis": {"type": "category"},
            "yAxis": {},
            "series": [{"type": "bar"}, {"type": "bar"}],
        },
        alt=f"Required versus existing AC and DC capacity in {choice}",
    )

n_districts = scores["district_id"].nunique()
brief = district_brief(r, n_districts)
invented = fact_check(brief, r, n_districts)
with st.container(border=True):
    st.markdown("**Brief**")
    st.markdown(brief)
    if invented:
        st.error(f"Numbers not found in the computed data: {', '.join(invented)}", title="Fact check failed")
    else:
        st.caption(":material/verified: Every number in this brief comes from the computed artifacts.")
    st.download_button(
        "Download PDF report",
        data=district_pdf(r, n_districts, fc[fc["district_id"] == did].sort_values("year")),
        file_name=f"chargegap_{did}.pdf",
        mime="application/pdf",
        icon=":material/picture_as_pdf:",
    )
footer()
