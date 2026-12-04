# Osteoporosis Risk and Healthcare Disparities (Data @ NEU, Group 6, Drift track)

A data pipeline that turns raw SWAN (Study of Women's Health Across the Nation) files
from two visits into one clean, validated SQLite database, plus regressions and a
Streamlit dashboard on top.

**Research question:** Do racial differences in bone density among midlife women persist
after accounting for income and insurance, and do they hold up through menopause?

**Main findings**
- Black women have higher spine and hip bone density than White women. Income and
  insurance don't explain it, and neither do exercise, calcium, steroids or smoking.
  Body size (BMI) explains part of it; about a 5% difference remains.
- About 10 years later, with most women past menopause, the gap is still there after
  controlling for menopausal status, and Black women lost bone at the same rate as White women.
- Black women are less often on osteoporosis medication, but mostly because their bones are
  denser; among women with the same bone density the gap is small and not significant.

## Setup

```bash
git clone https://github.com/avats123/Data-Club-Group-6.git
cd Data-Club-Group-6
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Getting the data

1. Make a free ICPSR account and download the SWAN public-use files (Stata format):
   - Baseline: ICPSR 28762 → `28762-0001-Data.dta`
   - Visit 10: ICPSR 32961 → `32961-0001-Data.dta`
2. Put both `.dta` files in `data/raw/`. They're listed in `config/visits.csv`.

**Never commit SWAN data.** The repo is public, and the ICPSR terms restrict
redistribution. `.gitignore` blocks `data/raw/`, `.dta`/`.sav` files and the database.

## Running it

```bash
python run_pipeline.py            # raw files -> data/swan.db
python analysis/model.py          # regressions -> model_results table
python analysis/missing_bmd.py    # missing-scan bias check -> bmd_missing_check table
streamlit run dashboard/app.py    # dashboard at http://localhost:8501
```

## How the pipeline works

| Step | File | What it does |
|---|---|---|
| Extract | `pipeline/extract.py` | Reads each visit file listed in `config/visits.csv` |
| Transform | `pipeline/transform.py` | Renames raw SWAN columns via `config/variable_map.csv`, stacks visits (one row per woman per visit), recodes −1/−7/−8/−9 to missing, adds labels, collapses insurance, fixes the smoking skip pattern, labels menopausal status, carries baseline-only variables (insurance) forward |
| Validate | `pipeline/validate.py` | Fails on missing IDs, duplicate (swanid, visit) rows or invalid race codes; checks row counts against the codebooks; warns on implausible values; reports missingness by visit |
| Load | `pipeline/load.py` | Writes `visits`, `counts_by_race`, and appends a row per visit to `pipeline_runs` (run history) |

Adding a variable or a visit means adding rows to the config CSVs, not changing code.

## Database tables (`data/swan.db`)

| Table | Made by | Contents |
|---|---|---|
| `visits` | pipeline | Clean data, one row per woman per visit |
| `counts_by_race` | pipeline | Women and BMD scans by visit and race |
| `pipeline_runs` | pipeline | One row per visit per run: rows, women, scans, run time |
| `model_results` | `analysis/model.py` | Every regression coefficient, CI and p-value |
| `bmd_missing_check` | `analysis/missing_bmd.py` | Women with vs. without scans |

## Limitations
- No BMD for Hispanic participants in the public data; about 30% of Black and White women
  lack scans (likely site-related). Hispanic women aren't in visit 10 at all.
- Income, insurance and menopausal status are participant-reported; insurance at visit 10
  is each woman's baseline insurance.
- About a third of women dropped out by visit 10.
- Age at final menstrual period isn't available for most women in these two files.

## Team

Ishaan Khanna, Avi Escobedo, Ansh Vats, Zayan Dilawar, Shalini Subramanian
