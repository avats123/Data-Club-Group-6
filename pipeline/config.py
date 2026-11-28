"""Shared paths and settings for the pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "swan.db"
CONFIG_DIR = ROOT / "config"
VISITS_FILE = CONFIG_DIR / "visits.csv"
VARIABLE_MAP_FILE = CONFIG_DIR / "variable_map.csv"

# TODO: fill these in from the SWAN codebook (special codes for
# "refused", "don't know", "not applicable", etc.). They get turned into NaN.
MISSING_CODES: list[float] = []

# Concepts that should be numeric after cleaning.
NUMERIC_CONCEPTS = ["age", "bmi", "spine_bmd", "hip_bmd", "age_fmp"]

# Plausible ranges used by validate.py. Values outside get flagged.
PLAUSIBLE_RANGES = {
    "age": (35, 90),
    "bmi": (12, 70),
    "spine_bmd": (0.3, 2.0),   # g/cm^2
    "hip_bmd": (0.3, 2.0),     # g/cm^2
    "age_fmp": (30, 65),
}

EARLY_MENOPAUSE_AGE = 45
