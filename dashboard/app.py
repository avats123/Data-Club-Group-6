"""Streamlit dashboard. Run with: streamlit run dashboard/app.py"""
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "swan.db"

st.set_page_config(page_title="Osteoporosis risk and disparities", layout="wide")
st.title("Osteoporosis risk and disparities in midlife women")

if not DB_PATH.exists():
    st.info("No database yet. Run `python run_pipeline.py` from the repo root, then refresh.")
    st.stop()


@st.cache_data
def query(sql: str) -> pd.DataFrame:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        return pd.read_sql(sql, conn)


st.header("Cohort overview")
counts = query("SELECT * FROM counts_by_race")
st.plotly_chart(
    px.bar(counts, x="race_label", y="n", color="visit", barmode="group",
           labels={"n": "Participants", "race_label": "Race/ethnicity"}),
    use_container_width=True,
)
# TODO: BMD explorer, menopause timing, model results
