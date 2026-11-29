"""Shared paths and settings for the pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "swan.db"
CONFIG_DIR = ROOT / "config"
VISITS_FILE = CONFIG_DIR / "visits.csv"
VARIABLE_MAP_FILE = CONFIG_DIR / "variable_map.csv"

# From the SWAN baseline codebook:
# -1 not applicable, -7 refused, -8 don't know, -9 missing. Turned into NaN.
MISSING_CODES: list[float] = [-1, -7, -8, -9]

# Columns where negative numbers are real values, not missing codes.
# (e.g. LMPDAY0, "days since baseline", is legitimately negative.)
MISSING_CODE_EXEMPT = ["swanid", "visit"]

# Concepts that should be numeric after cleaning.
NUMERIC_CONCEPTS = ["age", "bmi", "spine_bmd", "hip_bmd", "age_fmp"]

RACE_LABELS = {1: "Black", 2: "Chinese", 3: "Japanese", 4: "White", 5: "Hispanic"}
INCOME_LABELS = {1: "<$20k", 2: "$20k-49k", 3: "$50k-99k", 4: "$100k+"}

# Insurance is several yes/no flags (2 = yes). Checked in this order;
# the first "yes" wins, so someone with Medicaid + Medicare counts as Medicaid.
INSURANCE_PRIORITY = [
    ("ins_none", "Uninsured"),
    ("ins_medicaid", "Medicaid"),
    ("ins_prepaid", "Private"),
    ("ins_private", "Private"),
    ("ins_military", "Military/VA"),
    ("ins_medicare", "Medicare"),
]

# Plausible ranges used by validate.py. Values outside get flagged.
PLAUSIBLE_RANGES = {
    "age": (35, 90),
    "bmi": (12, 70),
    "spine_bmd": (0.3, 2.0),   # g/cm^2
    "hip_bmd": (0.3, 2.0),     # g/cm^2
    "age_fmp": (30, 65),
}

EARLY_MENOPAUSE_AGE = 45
