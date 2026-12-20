import pandas as pd
import streamlit as st
from components.data_access import footer

st.title("About the data", anchor=False)
st.warning(
    "This deployment runs on a **synthetic sample** that mimics the real sources' layouts. District names and "
    "approximate centroids are real; every count is simulated. Swap in real downloads with `data_source: raw`.",
    title="Sample data",
)
st.table(
    pd.DataFrame(
        [
            ["Bundesnetzagentur Ladesäulenregister", "Charge points: kW, plug, operator, date", "Supply", "CC BY 4.0"],
            ["KBA vehicle statistics (FZ1/FZ3)", "BEV and PHEV stock by district", "Demand", "dl-de/by-2-0"],
            ["Destatis / Regionalstatistik / Zensus", "Population, income, dwellings", "Home-charging proxy", "dl-de/by-2-0"],
            ["Bundesagentur für Arbeit Pendlerstatistik", "In- and out-commuters", "Demand beyond residence", "Terms of BA"],
            ["BASt traffic counts", "Motorway traffic", "Corridor demand", "Terms of BASt"],
            ["BKG VG250", "District boundaries and codes", "Maps and joins", "dl-de/by-2-0"],
        ],
        columns=["Source", "Content", "Used for", "Licence (check before use)"],
    )
)
st.subheader("What this must not be used for", anchor=False)
st.markdown(
    "- Investment or financing decisions about specific sites.\n"
    "- Claims about how much chargers are used: it measures availability, not utilization.\n"
    "- Grid connection or engineering assessments.\n"
    "- Ranking real districts publicly while it runs on the synthetic sample."
)
st.subheader("Known limits", anchor=False)
st.markdown(
    "- Retrospective validation measures where capacity was built, which also reflects subsidies and operator strategy.\n"
    "- Census housing data is older than registration data.\n"
    "- District borders change; the 2016 Göttingen/Osterode merger is mapped in `config/districts.yaml`."
)
footer()
