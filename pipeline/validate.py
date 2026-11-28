"""Validate: hard failures stop the pipeline, warnings are logged."""
import logging

import pandas as pd

from pipeline.config import PLAUSIBLE_RANGES

log = logging.getLogger(__name__)


def validate(df: pd.DataFrame) -> pd.DataFrame:
    errors = []

    if df["swanid"].isna().any():
        errors.append(f"{df['swanid'].isna().sum()} rows have no swanid")

    dupes = df.duplicated(subset=["swanid", "visit"]).sum()
    if dupes:
        errors.append(f"{dupes} duplicate (swanid, visit) pairs")

    for col, (lo, hi) in PLAUSIBLE_RANGES.items():
        if col in df.columns:
            bad = df[col].notna() & ~df[col].between(lo, hi)
            if bad.any():
                log.warning("%s: %s values outside [%s, %s]", col, bad.sum(), lo, hi)

    missing_pct = (df.isna().mean() * 100).round(1).sort_values(ascending=False)
    log.info("Percent missing by column:\n%s", missing_pct.to_string())

    if errors:
        raise ValueError("Validation failed:\n  " + "\n  ".join(errors))
    log.info("Validation passed: %s rows, %s women", len(df), df["swanid"].nunique())
    return df
