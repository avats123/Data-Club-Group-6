# Osteoporosis Risk and Healthcare Disparities (Data @ NEU, Group 6, Drift track)

A data pipeline that turns raw SWAN (Study of Women's Health Across the Nation) files from
two visits, about ten years apart, into one clean, validated SQLite database, plus
regressions, correlation heatmaps and a Streamlit dashboard on top.

**Research question:** Do racial differences in bone density among midlife women persist
after accounting for income and insurance, and do they hold up through menopause?

**At a glance:** 3,302 participants · 2 study waves 10 years apart · 5,547 records ·
1,600+ raw columns → 30 standardized fields · 100% cross-visit record linkage ·
one-command run in under a second

## Dashboard preview

**Each group's bone density gap vs. White women, as controls are added** (baseline). Black
women's gap barely moves when income and insurance are added (+0.073 → +0.072), shrinks only
when age and BMI are added, and stays well above zero. Chinese and Japanese women's gaps
disappear once body size is accounted for.

![Step chart: bone density gap as controls are added](figures/screenshot_step_chart.png)

**The same pattern among women with at least one osteoporosis risk factor** (visit 10, after
menopause for most women). The Black–White gap holds after controlling for menopausal status.

![Step chart for women with at least one risk factor](figures/screenshot_risk_factor.png)

**Ten-year bone loss.** Bars show the raw average change; the table shows each group's
difference from White women after controls. Black and White women lost bone at the same rate
(p = 0.54); Chinese women lost more spine bone (p < 0.001).

![Bar chart and table: 10-year change in spine bone density](figures/screenshot_bone_loss.png)

**Correlations between predictors** (no pair above |r| = 0.7, so the regressions can separate
each variable's effect):

![Correlation heatmap at baseline](figures/correlation_heatmap_visit0.png)

## Main findings

**Black women**
- Higher spine and hip bone density (BMD) than White women. Income and insurance don't
  explain it (the gap barely moves when they're added), and neither do exercise, calcium
  supplements, steroid use or smoking. Body size (BMI) explains part of it; about a 5%
  difference remains.
- About 10 years later, with most women past menopause, the gap is still there after
  controlling for menopausal status, and Black women lost bone at the same rate as White women.
- Less often on osteoporosis medication, but mostly because their bones are denser: among
  women with the same bone density the gap is small and not significant.
- The gap also holds among women with at least one osteoporosis risk factor (the group the
  proposal asked about): +0.072 spine and +0.062 hip after all controls.

**Chinese and Japanese women**
- Lower raw bone density than White women, but at the spine the difference disappears once
  BMI is controlled (smaller bodies have smaller bones, which read lower on DXA). Part of the
  hip gap remains.
- Over 10 years, Chinese women lost more spine bone and Japanese women more hip bone than
  White women.
- Chinese women are about 5 percentage points *less* likely than White women with the same
  bone density to be on osteoporosis medication (p ≈ 0.01), a possible sign of undertreatment.

**Menopause**
- Women in early perimenopause already have slightly lower BMD than premenopausal women of
  the same age; postmenopausal women have much lower BMD. Menopause doesn't explain the
  racial differences.

## Setup

```bash
git clone https://github.com/avats123/Data-Club-Group-6.git
cd Data-Club-Group-6
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Getting the data

1. Make a free ICPSR account and download the SWAN public-use files in Stata format:
   - Baseline (1996–97): ICPSR 28762 → `28762-0001-Data.dta`
   - Visit 10 (about 10 years later): ICPSR 32961 → `32961-0001-Data.dta`
2. Put both `.dta` files in `data/raw/`. They're listed in `config/visits.csv`.

**Never commit SWAN data.** The repo is public, and the ICPSR terms restrict
redistribution. `.gitignore` blocks `data/raw/`, `.dta`/`.sav` files and the database.
The figures in `figures/` only contain summary statistics, so they're safe to commit.

## Running it

One command runs everything in order and stops at the first failing step:

```bash
bash run_all.sh               # pipeline -> regressions -> missing-scan check -> heatmaps
bash run_all.sh --dashboard   # same, then opens the dashboard at http://localhost:8501
```

Or run the steps yourself, in this order (each uses the output of the one before):

```bash
python run_pipeline.py            # raw files -> data/swan.db
python analysis/model.py          # regressions -> model_results, risk_factors tables
python analysis/missing_bmd.py    # missing-scan bias check -> bmd_missing_check table
python analysis/heatmap.py        # correlation heatmaps -> figures/
streamlit run dashboard/app.py    # dashboard
```

Run `git pull` before starting work, so you begin from the latest version.

## Project structure

```
config/
  visits.csv            which raw file belongs to which visit
  variable_map.csv      SWAN column name -> readable name, per visit
pipeline/
  config.py             paths, missing codes, labels, expected counts
  extract.py            read raw files
  transform.py          rename, stack visits, clean, derive variables
  validate.py           quality checks
  load.py               write to SQLite + run log
run_pipeline.py         runs the four pipeline steps in order
run_all.sh              runs the pipeline, analyses and heatmaps in one command
analysis/
  model.py              all regressions
  missing_bmd.py        do women without scans differ?
  heatmap.py            correlation heatmaps + multicollinearity check
dashboard/
  app.py                Streamlit dashboard
figures/                saved heatmaps
data/raw/               SWAN files (not in git)
```

## How the pipeline works

```mermaid
flowchart LR
    A["ICPSR raw files<br/>baseline + visit 10"] --> B["Extract<br/>read files,<br/>fingerprint inputs"]
    C["config/<br/>visits.csv<br/>variable_map.csv"] --> B
    B --> D["Transform<br/>rename, stack visits,<br/>recode, derive"]
    D --> E{"Validate<br/>codebook counts,<br/>IDs, duplicates"}
    E -- pass --> F[("SQLite<br/>swan.db")]
    E -- fail --> X["Stop with<br/>clear error"]
    F --> G["Analysis<br/>regressions,<br/>heatmaps"]
    G --> F
    F --> H["Streamlit<br/>dashboard"]
    F --> L["Run log +<br/>input fingerprints"]
```

| Step | File | What it does |
|---|---|---|
| Extract | `pipeline/extract.py` | Reads each visit file listed in `config/visits.csv`, and records each file's size and SHA-256 fingerprint |
| Transform | `pipeline/transform.py` | Renames raw SWAN columns via `config/variable_map.csv` and stacks visits (one row per woman per visit); recodes −1/−7/−8/−9 to missing; adds race, income and menopause labels; collapses six insurance yes/no questions into one category; rebuilds smoking status (never-smokers were skipped on "do you smoke now"); copies baseline-only variables (insurance) forward to visit 10 |
| Validate | `pipeline/validate.py` | Stops on missing IDs, duplicate (woman, visit) rows or invalid race codes; checks each visit's row count against its codebook; warns on implausible values; reports missingness by visit |
| Load | `pipeline/load.py` | Writes `visits` and `counts_by_race`; appends a row per visit to `pipeline_runs` (what came out) and a row per raw file to `pipeline_inputs` (what went in) |

Adding a variable or a visit means adding rows to the config CSVs, not changing code.

**Monitoring and data lineage.** Every run leaves a record of what went in and what came out.
A file's fingerprint (SHA-256 hash) is identical every time the file is unchanged and
completely different if a single byte changes, so any result can be traced back to the exact
version of the data that produced it. That matters because ICPSR does release corrected files
(the visit 10 codebook notes a fix to spine BMD for 43 participants).

**Variables used:** race, age, BMI, income, insurance, smoking, exercise, calcium
supplements, steroid use, broken bones, menopausal status, spine and total hip BMD, and
(visit 10) osteoporosis medication.

## Analyses (`analysis/model.py`)

All results are saved to the `model_results` table. White women, $50k–99k income, private
insurance, never smokers and pre/perimenopausal women are the comparison groups. Models in
the same step-by-step series use the same women, so their race numbers compare fairly.

| Analysis | Outcome | Steps |
|---|---|---|
| `baseline` | Spine or hip BMD at baseline | race only → + income & insurance → + age & BMI → + exercise, calcium, steroids, smoking; plus a menopause-control model and a race × early perimenopause model |
| `visit10` | Spine or hip BMD at visit 10 | race only → + income & insurance → + age & BMI → + menopausal status |
| `change` | 10-year change in BMD | race + baseline income, insurance, age, BMI + visit 10 menopausal status |
| `osteo_med` | On osteoporosis medication at visit 10 (0/1) | raw → + hip BMD → + age, income, insurance (linear probability model: coefficients are percentage-point differences) |
| `visit10_risk` | Spine or hip BMD at visit 10, women with at least one risk factor | same steps as `visit10` |

**Risk factors** (saved per woman to the `risk_factors` table): current smoker, ever used
steroids or no exercise (from baseline), a broken bone since age 20 or since the previous
visit, or BMI under 20. 1,133 of the 2,245 visit 10 women have at least one.

`analysis/heatmap.py` draws one correlation heatmap per visit (mixing visits would count most
women twice and exaggerate age effects) and checks that no two predictors are correlated
above |r| = 0.7. None are; the strongest pair is income and exercise (r = 0.28).

## Dashboard (`dashboard/app.py`)

A sidebar switch changes every chart between spine and hip BMD. Each racial group has one
colorblind-safe color, the same in every chart.

| Tab | Contents |
|---|---|
| 1. Data & pipeline | Who has a bone scan; whether women without scans differ; % missing per column; pipeline run history and input-file fingerprints |
| 2. Exploration | BMD by race with income/insurance filters; histograms by race and menopausal status; income and insurance by race; BMD by income within race; BMD vs BMI |
| 3. Results (baseline) | Step chart of each group's gap vs White women as controls are added; lifestyle effects; menopause models |
| 4. Ten years later | Menopausal status by race; BMD by menopausal status (groups under 20 women hidden by default, with a checkbox to show them and a highlighted count table); visit 10 step chart; the same chart for women with at least one risk factor, with % of each risk factor by race; 10-year bone loss; osteoporosis medication with sample sizes |

## Database tables (`data/swan.db`)

| Table | Made by | Contents |
|---|---|---|
| `visits` | pipeline | Clean data, one row per woman per visit |
| `counts_by_race` | pipeline | Women and BMD scans by visit and race |
| `pipeline_runs` | pipeline | One row per visit per run: rows, women, scans, run time |
| `pipeline_inputs` | pipeline | One row per raw file per run: filename, size, SHA-256 fingerprint |
| `risk_factors` | `analysis/model.py` | Each visit 10 woman's risk-factor flags |
| `model_results` | `analysis/model.py` | Every regression coefficient, CI and p-value |
| `bmd_missing_check` | `analysis/missing_bmd.py` | Women with vs. without scans |

## Limitations

- **Coverage:** no BMD for Hispanic participants in the public data, and about 30% of Black
  and White women lack scans (likely because some sites didn't do them). Scanned Black women
  were *lower* income than unscanned ones, so this doesn't explain the higher BMD. Hispanic
  women aren't in visit 10.
- **Dropout:** 2,245 of 3,302 women were seen at visit 10.
- **Self-report:** income, insurance, smoking and menopausal status are participant-reported.
  Insurance at visit 10 is each woman's baseline insurance (it wasn't asked again).
- **Small groups:** some menopause groups for Chinese and Japanese women have fewer than 20
  women, and few Black women fall in the lowest bone density group, so the undertreatment
  comparison for Black women is weak.
- **Menopause timing:** age at final menstrual period isn't available for most women in these
  two files; testing it would need the other SWAN visits.
- **What "race" means here:** race is self-reported and bundles ancestry, environment and
  experience. A remaining gap means the measured factors don't explain it, not that it's
  genetic.

## Next steps

- Add SWAN visits 1–9 (config rows only) to estimate each woman's age at final menstrual
  period and test whether earlier menopause changes the racial gap.
- Look further at osteoporosis treatment for Chinese women.
- Join the screener file (education, self-reported osteoporosis diagnosis) by `SWANID`.

## Team

Ishaan Khanna, Avi Escobedo, Ansh Vats, Zayan Dilawar, Shalini Subramanian
