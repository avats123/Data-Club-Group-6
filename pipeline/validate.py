"""Validate: hard failures stop the pipeline, warnings are logged."""
import logging

import pandas as pd

from pipeline.config import EXPECTED_ROWS, PLAUSIBLE_RANGES, VALID_RACE_CODES

log = logging.getLogger(__name__)


def validate(df: pd.DataFrame) -> pd.DataFrame:
    errors = []

    if df["swanid"].isna().any():
        errors.append(f"{df['swanid'].isna().sum()} rows have no swanid")

    dupes = df.duplicated(subset=["swanid", "visit"]).sum()
    if dupes:
        errors.append(f"{dupes} duplicate (swanid, visit) pairs")

    # Codebook checks: does each visit have the number of women ICPSR documents?
    rows_per_visit = df["visit"].value_counts().to_dict()
    for visit, expected in EXPECTED_ROWS.items():
        got = rows_per_visit.get(visit)
        if got is not None and got != expected:
            log.warning("Visit %s: %s rows, codebook says %s", visit, got, expected)
        elif got is not None:
            log.info("Visit %s: %s rows, matches codebook", visit, got)

    if "race" in df.columns:
        bad_race = df["race"].notna() & ~df["race"].isin(VALID_RACE_CODES)
        if bad_race.any():
            errors.append(f"{bad_race.sum()} rows have race codes outside {sorted(VALID_RACE_CODES)}")

    for col, (lo, hi) in PLAUSIBLE_RANGES.items():
        if col in df.columns:
            bad = df[col].notna() & ~df[col].between(lo, hi)
            if bad.any():
                log.warning("%s: %s values outside [%s, %s]", col, bad.sum(), lo, hi)

    missing_pct = (df.drop(columns="visit").isna().groupby(df["visit"]).mean().T * 100).round(1)
    missing_pct = missing_pct.sort_values(missing_pct.columns[0], ascending=False)
    missing_pct.columns = [f"visit {v}" for v in missing_pct.columns]
    log.info("Percent missing by column and visit:\n%s", missing_pct.to_string())

    if errors:
        raise ValueError("Validation failed:\n  " + "\n  ".join(errors))
    log.info("Validation passed: %s rows, %s women, visits %s",
             len(df), df["swanid"].nunique(), sorted(rows_per_visit))
    return df
