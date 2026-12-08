"""TIDEVISION AI - Global Climate Intelligence & Predictive Sea Level Analytics Platform.

Run:  streamlit run app.py
(The previous single-page dashboard is preserved as ``legacy_app.py``.)
"""

from __future__ import annotations

import streamlit as st

from src import config as C
from src.visualization.dashboard_components import brand_html
from streamlit_app.common import apply_theme, sidebar_controls

st.set_page_config(page_title=f"{C.APP_NAME} | {C.TAGLINE}", page_icon="\U0001F30A", layout="wide",
                   initial_sidebar_state="expanded")
apply_theme()

PAGES = [
    ("Global Intelligence Overview", "streamlit_app/pages/01_overview.py", "\U0001F30D"),
    ("Historical Sea Level Explorer", "streamlit_app/pages/02_explorer.py", "\U0001F4C8"),
    ("OceanData Pipeline & Lineage", "streamlit_app/pages/03_pipeline.py", "\U0001F9EC"),
    ("Climate Data Laboratory", "streamlit_app/pages/04_data_lab.py", "\U0001F9EA"),
    ("Analytics & Statistical Intelligence", "streamlit_app/pages/05_analytics.py", "\U0001F4CA"),
    ("TideCast Forecasting Engine", "streamlit_app/pages/06_forecast.py", "\U0001F52E"),
    ("Model Intelligence & Diagnostics", "streamlit_app/pages/07_models.py", "\U0001F9E0"),
    ("Uncertainty & Sensitivity Lab", "streamlit_app/pages/08_uncertainty.py", "\U0001F3AF"),
    ("Insights & Reports", "streamlit_app/pages/09_reports.py", "\U0001F4C4"),
    ("Methodology & Limitations", "streamlit_app/pages/10_methodology.py", "\U0001F4D8"),
    ("Climate Analytics Laboratory", "streamlit_app/pages/11_climate_lab.py", "\U0001F52C"),
    ("Predictive Climate Intelligence", "streamlit_app/pages/12_predictive.py", "\U0001F9ED"),
]

with st.sidebar:
    st.markdown(brand_html(C.APP_NAME, C.TAGLINE), unsafe_allow_html=True)
navigation = st.navigation([st.Page(path, title=title, icon=icon) for title, path, icon in PAGES])
sidebar_controls()
navigation.run()
