"""ChargeGap Germany dashboard. Run with:  streamlit run app/streamlit_app.py"""

import streamlit as st

st.set_page_config(page_title="ChargeGap Germany", page_icon=":material/ev_station:", layout="wide")

page = st.navigation(
    [
        st.Page(
            "app_pages/home.py",
            title="Overview",
            icon=":material/home:",
            default=True,
            help="The problem, headline numbers and where to start.",
        ),
        st.Page(
            "app_pages/gap_map.py",
            title="Gap map",
            icon=":material/map:",
            help="District map coloured by AC, DC or combined gap score, filterable by year.",
        ),
        st.Page(
            "app_pages/ranking.py",
            title="Ranking",
            icon=":material/format_list_numbered:",
            help="Ranked districts with rank stability, uncertainty and top drivers.",
        ),
        st.Page(
            "app_pages/district_detail.py",
            title="District detail",
            icon=":material/location_city:",
            help="Demand, supply, EV forecast interval, drivers and a short brief for one district.",
        ),
        st.Page(
            "app_pages/forecast_backtest.py",
            title="Forecast and backtest",
            icon=":material/query_stats:",
            help="Forecast accuracy, retrospective validation, sensitivity, bias and failures.",
        ),
        st.Page(
            "app_pages/scenarios.py",
            title="Scenarios and budget",
            icon=":material/tune:",
            help="Where the next 100 chargers help most, and what-if scenarios with sliders.",
        ),
        st.Page(
            "app_pages/about_data.py",
            title="About the data",
            icon=":material/description:",
            help="Sources, licences, limits and what this must not be used for.",
        ),
    ],
    position="top",
)
page.run()
