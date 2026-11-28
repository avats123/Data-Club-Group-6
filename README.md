# Osteoporosis Risk and Healthcare Disparities (Data @ NEU, Group 6, Drift track)

A data pipeline that turns raw SWAN (Study of Women's Health Across the Nation)
visit files into one clean, validated SQLite table, plus a Streamlit dashboard on top.

**Research question:** _TODO: write the final question here once the outcome is chosen._

## Setup

```bash
git clone https://github.com/avats123/Data-Club-Group-6.git
cd Data-Club-Group-6
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Getting the data

1. Make a free ICPSR account and download the SWAN public-use files:
   https://www.icpsr.umich.edu/sites/icpsr/view/collections/253
2. Put the data files in `data/raw/` (Stata `.dta` is easiest).
3. List them in `config/visits.csv`.

**Never commit SWAN data.** The repo is public, and the ICPSR terms restrict
redistribution. `.gitignore` blocks `data/raw/`, `.dta`/`.sav` files and the database.
Clear notebook outputs before committing (they can show individual rows).

## How the pipeline works

| Step | File | What it does |
|---|---|---|
| Extract | `pipeline/extract.py` | Reads each visit file listed in `config/visits.csv` |
| Transform | `pipeline/transform.py` | Renames raw SWAN columns to readable names via `config/variable_map.csv`, stacks visits into one long table, recodes missing-value codes, derives `early_meno` |
| Validate | `pipeline/validate.py` | Fails on missing IDs or duplicate (swanid, visit) rows; warns on implausible values; reports missingness |
| Load | `pipeline/load.py` | Writes `visits` and summary tables to `data/swan.db` |

Run it:

```bash
python run_pipeline.py
streamlit run dashboard/app.py
```

## Filling in `config/variable_map.csv`

Each row maps one concept at one visit to its raw SWAN column name:

| concept | visit | raw_name |
|---|---|---|
| spine_bmd | 0 | _name from codebook_ |

Find names in the ICPSR codebook for each visit. Add rows for every visit you use.
Missing-value codes from the codebook go in `MISSING_CODES` in `pipeline/config.py`.

## Team

Ishaan Khanna, Avi Escobedo, Ansh Vats, Zayan Dilawar, Shalini Subramanian
