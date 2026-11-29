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
counts = query("SELECT * FROM counts_by_race WHERE visit = 0")
counts["Has spine BMD"] = counts["n_spine_bmd"]
counts["No spine BMD"] = counts["n"] - counts["n_spine_bmd"]
long = counts.melt(id_vars="race_label", value_vars=["Has spine BMD", "No spine BMD"],
                   var_name="BMD scan", value_name="Participants")
st.plotly_chart(
    px.bar(long, x="race_label", y="Participants", color="BMD scan",
           labels={"race_label": "Race/ethnicity"}),
    use_container_width=True,
)
st.caption("Baseline visit. BMD scans weren't done for Hispanic participants in the public data, "
           "so BMD comparisons cover Black, Chinese, Japanese and White women.")
# TODO: BMD explorer, menopause timing, model results
