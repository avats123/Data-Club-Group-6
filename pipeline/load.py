"""Load: write the clean table, dashboard summaries, and a run log to SQLite."""
import logging
import sqlite3
from contextlib import closing
from datetime import datetime

import pandas as pd

from pipeline.config import DB_PATH

log = logging.getLogger(__name__)


def load(df: pd.DataFrame, db_path=DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn:
        df.to_sql("visits", conn, if_exists="replace", index=False)

        if "race_label" in df.columns:
            counts = (df.groupby(["visit", "race_label"])
                        .agg(n=("swanid", "size"),
                             n_spine_bmd=("spine_bmd", "count"),
                             n_hip_bmd=("hip_bmd", "count"))
                        .reset_index())
            counts.to_sql("counts_by_race", conn, if_exists="replace", index=False)

        conn.commit()
    log.info("Wrote %s rows to %s", len(df), db_path)


def log_run(df: pd.DataFrame, seconds: float, db_path=DB_PATH) -> None:
    """Append one row per visit to pipeline_runs, so every run leaves a record (monitoring)."""
    run_at = datetime.now().isoformat(timespec="seconds")
    runs = (df.groupby("visit")
              .agg(rows=("swanid", "size"), women=("swanid", "nunique"),
                   with_spine_bmd=("spine_bmd", "count"))
              .reset_index())
    runs.insert(0, "run_at", run_at)
    runs["columns"] = df.shape[1]
    runs["seconds"] = round(seconds, 2)
    with closing(sqlite3.connect(db_path)) as conn:
        runs.to_sql("pipeline_runs", conn, if_exists="append", index=False)
        conn.commit()
    log.info("Logged run at %s to pipeline_runs", run_at)
