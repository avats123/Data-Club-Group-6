"""Transform: rename raw columns via the variable map, stack visits, clean."""
import logging

import numpy as np
import pandas as pd

from pipeline.config import (CARRY_FORWARD_FROM_BASELINE, EARLY_MENOPAUSE_AGE,
                             INCOME_LABELS, INSURANCE_PRIORITY, MENO_GROUPS,
                             MENO_LABELS, MISSING_CODE_EXEMPT, MISSING_CODES,
                             NUMERIC_CONCEPTS, RACE_LABELS, VARIABLE_MAP_FILE)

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


def insurance_group(df: pd.DataFrame) -> pd.Series:
    """Collapse the yes/no insurance flags into one category."""
    flags = [(col, label) for col, label in INSURANCE_PRIORITY if col in df.columns]
    if not flags:
        return pd.Series(pd.NA, index=df.index, dtype="string")
    conditions = [df[col].eq(2) for col, _ in flags]
    labels = [label for _, label in flags]
    group = pd.Series(np.select(conditions, labels, default="Other"), index=df.index)
    all_missing = df[[col for col, _ in flags]].isna().all(axis=1)
    return group.mask(all_missing).astype("string")


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # 1. Special missing-value codes -> NaN (every column except exempt ones)
    code_cols = [c for c in df.columns if c not in MISSING_CODE_EXEMPT]
    df[code_cols] = df[code_cols].replace(MISSING_CODES, np.nan)
    n_recoded = int(df[code_cols].isna().sum().sum())
    log.info("Missing after recoding special codes: %s cells", n_recoded)

    # 2. Make sure measurement columns are numeric
    for col in NUMERIC_CONCEPTS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # 3. Readable labels and derived columns for analysis + dashboard
    if "race" in df.columns:
        df["race_label"] = df["race"].map(RACE_LABELS).astype("string")
    if "income" in df.columns:
        df["income_label"] = df["income"].map(INCOME_LABELS).astype("string")
    df["insurance_group"] = insurance_group(df)

    # "Do you smoke now" was skipped for never-smokers (coded -1, now NaN).
    # Rebuild it so never-smokers count as "Never" instead of missing.
    if {"smoking_ever", "smoking_now"} <= set(df.columns):
        df["smoking_status"] = pd.Series(
            np.select(
                [df["smoking_ever"].eq(1), df["smoking_now"].eq(2), df["smoking_now"].eq(1)],
                ["Never", "Current", "Former"],
                default="",
            ),
            index=df.index,
        ).replace("", pd.NA).astype("string")

    # Menopausal status labels (same codes at every visit)
    if "meno_status" in df.columns:
        df["meno_label"] = df["meno_status"].map(MENO_LABELS).astype("string")
        df["meno_group"] = df["meno_status"].map(MENO_GROUPS).astype("string")

    # Variables only asked at baseline: copy each woman's baseline value to later visits
    if (df["visit"] == 0).any():
        base = df[df["visit"] == 0].set_index("swanid")
        for col in CARRY_FORWARD_FROM_BASELINE:
            if col in df.columns:
                filled = df[col].isna() & df["visit"].ne(0)
                df[col] = df[col].fillna(df["swanid"].map(base[col]))
                log.info("Carried %s forward from baseline for %s rows", col, int(filled.sum()))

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
