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
NUMERIC_CONCEPTS = ["age", "bmi", "spine_bmd", "hip_bmd", "age_fmp", "exercise", "calcium_supp_mg", "fracture_recent"]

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

# SWAN menopausal status codes (same scheme at every visit; see visit 10 codebook)
MENO_LABELS = {
    1: "Surgical post (ovaries removed)", 2: "Natural post", 3: "Late peri",
    4: "Early peri", 5: "Pre", 6: "Pregnant/breastfeeding",
    7: "Unknown (hormone use)", 8: "Unknown (hysterectomy)",
}
# Simpler groups for modeling (small categories combined)
MENO_GROUPS = {
    1: "Surgical post", 2: "Natural post", 3: "Pre/peri", 4: "Pre/peri", 5: "Pre/peri",
    7: "Unknown", 8: "Unknown",
}

# Columns not asked at later visits: copy each woman's baseline value forward.
# Insurance was only asked at baseline, so visit 10 uses her baseline insurance.
CARRY_FORWARD_FROM_BASELINE = ["insurance_group"]

# Expected rows per visit (from the ICPSR codebooks). validate.py warns on a mismatch,
# which would catch a wrong file or a new ICPSR release.
EXPECTED_ROWS = {0: 3302, 10: 2245}
VALID_RACE_CODES = {1, 2, 3, 4, 5}
