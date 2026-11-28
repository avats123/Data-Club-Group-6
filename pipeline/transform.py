"""Transform: rename raw columns via the variable map, stack visits, clean."""
import logging

import numpy as np
import pandas as pd

from pipeline.config import (EARLY_MENOPAUSE_AGE, MISSING_CODES,
                             NUMERIC_CONCEPTS, VARIABLE_MAP_FILE)

log = logging.getLogger(__name__)


def load_variable_map() -> pd.DataFrame:
    vm = pd.read_csv(VARIABLE_MAP_FILE, dtype={"raw_name": "string"})
    return vm.dropna(subset=["raw_name"])


def harmonize(frames: dict[int, pd.DataFrame], vm: pd.DataFrame) -> pd.DataFrame:
    """Turn separate wide visit files into one long table: one row per (swanid, visit)."""
    stacked = []
    for visit, df in frames.items():
        m = vm[vm["visit"] == visit]
        if "swanid" not in set(m["concept"]):
            raise ValueError(
                f"Visit {visit}: no raw_name for 'swanid' in config/variable_map.csv"
            )
        raw_cols = m["raw_name"].tolist()
        missing = [c for c in raw_cols if c not in df.columns]
        if missing:
            raise KeyError(f"Visit {visit}: columns not found in raw file: {missing}")

        sub = df[raw_cols].rename(columns=dict(zip(m["raw_name"], m["concept"])))
        sub["visit"] = visit
        stacked.append(sub)
        log.info("Visit %s: kept %s mapped columns", visit, len(raw_cols))
    return pd.concat(stacked, ignore_index=True)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    for col in NUMERIC_CONCEPTS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            if MISSING_CODES:
                df[col] = df[col].replace(MISSING_CODES, np.nan)

    if "age_fmp" in df.columns:
        early = df["age_fmp"].lt(EARLY_MENOPAUSE_AGE).astype("boolean")
        df["early_meno"] = early.mask(df["age_fmp"].isna())

    before = len(df)
    df = df.drop_duplicates()
    if len(df) < before:
        log.info("Dropped %s exact duplicate rows", before - len(df))
    return df


def transform(frames: dict[int, pd.DataFrame]) -> pd.DataFrame:
    return clean(harmonize(frames, load_variable_map()))
