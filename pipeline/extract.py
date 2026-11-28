"""Extract: read the raw SWAN visit files listed in config/visits.csv."""
import logging

import pandas as pd

from pipeline.config import RAW_DIR, VISITS_FILE

log = logging.getLogger(__name__)


def read_raw(filename: str) -> pd.DataFrame:
    path = RAW_DIR / filename
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Download it from ICPSR into data/raw/ "
            f"and check the filename in config/visits.csv."
        )
    suffix = path.suffix.lower()
    if suffix == ".dta":
        return pd.read_stata(path, convert_categoricals=False)
    if suffix == ".sav":
        return pd.read_spss(path, convert_categoricals=False)  # needs pyreadstat
    if suffix in (".tsv", ".txt"):
        return pd.read_csv(path, sep="\t", low_memory=False)
    if suffix == ".csv":
        return pd.read_csv(path, low_memory=False)
    raise ValueError(f"Unsupported file type: {suffix}")


def extract() -> dict[int, pd.DataFrame]:
    visits = pd.read_csv(VISITS_FILE)
    frames = {}
    for row in visits.itertuples(index=False):
        df = read_raw(row.filename)
        log.info("Visit %s: read %s rows x %s cols from %s",
                 row.visit, len(df), df.shape[1], row.filename)
        frames[int(row.visit)] = df
    return frames
