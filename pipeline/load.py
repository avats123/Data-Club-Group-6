"""Load: write the clean table and dashboard summary tables to SQLite."""
import logging
import sqlite3
from contextlib import closing

import pandas as pd

from pipeline.config import DB_PATH

log = logging.getLogger(__name__)


def load(df: pd.DataFrame, db_path=DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as conn:
        df.to_sql("visits", conn, if_exists="replace", index=False)

        if "race" in df.columns:
            counts = df.groupby(["visit", "race"]).size().reset_index(name="n")
            counts.to_sql("counts_by_race", conn, if_exists="replace", index=False)

        conn.commit()
    log.info("Wrote %s rows to %s", len(df), db_path)
