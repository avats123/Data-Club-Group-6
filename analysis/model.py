"""Regressions for the SWAN bone density project.

Run from the repo root (after run_pipeline.py):
    python analysis/model.py

Four analyses, all saved to the model_results table in data/swan.db:

1. baseline  (visit 0, 1996-97): does BMD differ by race after controls?
     unadjusted   : BMD ~ race
     ses          : + income + insurance
     adjusted     : + age + BMI
     lifestyle    : + exercise + calcium supplements + steroid use + smoking
     meno_control : adjusted + early perimenopause
     menopause    : adjusted + early_peri + race x early_peri  (does the gap differ by stage?)
2. visit10   (about 10 years later, most women past menopause):
     unadjusted / ses / adjusted, then menopause: + menopausal status group
3. change    : 10-year change in BMD (visit 10 minus baseline) ~ race + baseline controls
               + visit 10 menopausal status. Did any group lose bone faster?
4. osteo_med : on osteoporosis medication at visit 10 (0/1) ~ race, then + hip BMD,
               then + age, income, insurance. A linear probability model: each
               coefficient is a difference in the chance of being on medication.

White women, $50k-99k income, private insurance, never smokers and pre/perimenopausal
women are the comparison groups. Models in the same step-by-step series use the same
women, so their race numbers compare fairly.
"""
import re
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
import statsmodels.formula.api as smf

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "swan.db"

# Medicaid, Medicare and military are tiny groups on their own, so combine them.
INSURANCE_SIMPLE = {
    "Private": "Private", "Uninsured": "Uninsured", "Other": "Other",
    "Medicaid": "Public", "Medicare": "Public", "Military/VA": "Public",
}

RACE = "C(race, Treatment('White'))"
INCOME = "C(income, Treatment('$50k-99k'))"
INSURANCE = "C(insurance, Treatment('Private'))"
SMOKING = "C(smoking, Treatment('Never'))"
MENO = "C(meno_group, Treatment('Pre/peri'))"

CONTROLS = ["race", "income", "insurance", "age", "bmi"]
LIFESTYLE = ["exercise", "calcium_100mg", "steroid_ever", "smoking"]

BASELINE_FORMULAS = {
    "unadjusted": f"{{y}} ~ {RACE}",
    "ses": f"{{y}} ~ {RACE} + {INCOME} + {INSURANCE}",
    "adjusted": f"{{y}} ~ {RACE} + {INCOME} + {INSURANCE} + age + bmi",
    "lifestyle": f"{{y}} ~ {RACE} + {INCOME} + {INSURANCE} + age + bmi"
                 f" + exercise + calcium_100mg + steroid_ever + {SMOKING}",
    "meno_control": f"{{y}} ~ {RACE} + early_peri + {INCOME} + {INSURANCE} + age + bmi",
    "menopause": f"{{y}} ~ {RACE} * early_peri + {INCOME} + {INSURANCE} + age + bmi",
}
VISIT10_FORMULAS = {
    "unadjusted": f"{{y}} ~ {RACE}",
    "ses": f"{{y}} ~ {RACE} + {INCOME} + {INSURANCE}",
    "adjusted": f"{{y}} ~ {RACE} + {INCOME} + {INSURANCE} + age + bmi",
    "menopause": f"{{y}} ~ {RACE} + {INCOME} + {INSURANCE} + age + bmi + {MENO}",
}
CHANGE_FORMULA = f"{{y}} ~ {RACE} + {INCOME} + {INSURANCE} + age + bmi + {MENO}"
MED_FORMULAS = {
    "raw": f"on_med ~ {RACE}",
    "same_bmd": f"on_med ~ {RACE} + hip_bmd",
    "same_bmd_ses": f"on_med ~ {RACE} + hip_bmd + age + {INCOME} + {INSURANCE}",
}


# ------------------------------------------------------------------ data prep
def read_visits() -> pd.DataFrame:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        return pd.read_sql("SELECT * FROM visits", conn)


def shape(df: pd.DataFrame) -> pd.DataFrame:
    """Rename pipeline columns to the short names the formulas use."""
    out = pd.DataFrame({
        "swanid": df["swanid"],
        "spine_bmd": df["spine_bmd"],
        "hip_bmd": df["hip_bmd"],
        "race": df["race_label"],
        "income": df["income_label"],
        "insurance": df["insurance_group"].map(INSURANCE_SIMPLE),
        "age": df["age"],
        "bmi": df["bmi"],
    }, index=df.index)
    if "meno_group" in df:
        out["meno_group"] = df["meno_group"]
    if "meno_status" in df:
        # 4 = early perimenopause -> 1, 5 = premenopause -> 0, anything else -> blank
        out["early_peri"] = df["meno_status"].map({4: 1, 5: 0})
    if "exercise" in df:
        out["exercise"] = df["exercise"]                      # 1 never ... 6 > once a week
    if "calcium_supp_mg" in df:
        out["calcium_100mg"] = df["calcium_supp_mg"] / 100    # per 100 mg, easier to read
    if "steroid_ever" in df:
        out["steroid_ever"] = df["steroid_ever"].map({1: 0, 2: 1})
    if "smoking_status" in df:
        out["smoking"] = df["smoking_status"]
    if "osteo_med" in df:
        out["on_med"] = df["osteo_med"].map({1: 0, 2: 1})
    return out


def prepare(visits: pd.DataFrame | None = None) -> pd.DataFrame:
    """Baseline (visit 0) data, shaped for modeling."""
    v = read_visits() if visits is None else visits
    return shape(v[v["visit"] == 0])


def prepare_visit10(visits: pd.DataFrame) -> pd.DataFrame:
    return shape(visits[visits["visit"] == 10])


def prepare_change(visits: pd.DataFrame) -> pd.DataFrame:
    """One row per woman measured at both visits: BMD change plus baseline controls."""
    base = prepare(visits).set_index("swanid")
    v10 = prepare_visit10(visits).set_index("swanid")
    both = base[CONTROLS].join(v10[["meno_group"]], how="inner")
    for y in ["spine_bmd", "hip_bmd"]:
        both[y] = v10[y] - base[y]           # negative = bone lost over ~10 years
    return both.reset_index()


def has_lifestyle(data: pd.DataFrame) -> bool:
    return all(c in data.columns and data[c].notna().any() for c in LIFESTYLE)


# ------------------------------------------------------------------ fitting
def clean_term(term: str) -> str:
    """Turn patsy names like C(race, Treatment('White'))[T.Black] into 'race: Black'."""
    term = re.sub(r"C\((\w+), Treatment\('.*?'\)\)\[T\.(.+?)\]", r"\1: \2", term)
    return term.replace(":early_peri", " x early peri").replace("early_peri", "early peri")


def fit_rows(formula: str, data: pd.DataFrame, analysis: str, outcome: str, model: str) -> list:
    res = smf.ols(formula, data=data).fit()
    ci = res.conf_int()
    return [{
        "analysis": analysis, "outcome": outcome, "model": model, "term": clean_term(t),
        "coef": res.params[t], "se": res.bse[t], "p_value": res.pvalues[t],
        "ci_low": ci.loc[t, 0], "ci_high": ci.loc[t, 1],
        "n": int(res.nobs), "r_squared": res.rsquared,
    } for t in res.params.index]


def fit_baseline(data: pd.DataFrame) -> list:
    life = has_lifestyle(data)
    formulas = {k: v for k, v in BASELINE_FORMULAS.items() if life or k != "lifestyle"}
    step_vars = CONTROLS + (LIFESTYLE if life else [])
    rows = []
    for y in ["spine_bmd", "hip_bmd"]:
        for name, f in formulas.items():
            if name in ("menopause", "meno_control"):
                needed = [y] + CONTROLS + ["early_peri"]
            else:
                needed = [y] + step_vars      # same women for every step-by-step model
            rows += fit_rows(f.format(y=y), data.dropna(subset=needed), "baseline", y, name)
    return rows


def fit_visit10(data: pd.DataFrame) -> list:
    rows = []
    for y in ["spine_bmd", "hip_bmd"]:
        d = data.dropna(subset=[y] + CONTROLS + ["meno_group"])    # same women for all four
        for name, f in VISIT10_FORMULAS.items():
            rows += fit_rows(f.format(y=y), d, "visit10", y, name)
    return rows


def fit_change(data: pd.DataFrame) -> list:
    rows = []
    for y in ["spine_bmd", "hip_bmd"]:
        d = data.dropna(subset=[y] + CONTROLS + ["meno_group"])
        rows += fit_rows(CHANGE_FORMULA.format(y=y), d, "change", y, "change")
    return rows


def fit_meds(data: pd.DataFrame) -> list:
    d = data.dropna(subset=["on_med", "hip_bmd", "race", "age", "income", "insurance"])
    return [r for name, f in MED_FORMULAS.items() for r in fit_rows(f, d, "osteo_med", "on_med", name)]


def fit_all(visits: pd.DataFrame) -> pd.DataFrame:
    rows = fit_baseline(prepare(visits))
    if (visits["visit"] == 10).any():
        rows += fit_visit10(prepare_visit10(visits))
        rows += fit_change(prepare_change(visits))
        rows += fit_meds(prepare_visit10(visits))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ output
def report(results: pd.DataFrame) -> None:
    show = results[results["term"].str.match(r"race|early peri|meno_group|hip_bmd")]
    for (analysis, outcome, model), g in show.groupby(["analysis", "outcome", "model"], sort=False):
        n, r2 = g["n"].iloc[0], g["r_squared"].iloc[0]
        print(f"\n=== {analysis} | {outcome} | {model} | n = {n}, R^2 = {r2:.3f} ===")
        if analysis == "osteo_med":
            print("difference vs White women in chance of being on medication (0.05 = 5 points)")
        elif analysis == "change":
            print("difference vs White women in 10-year BMD change (g/cm^2); + = lost less bone")
        else:
            print("difference vs comparison group (g/cm^2), with 95% CI and p-value")
        for r in g.itertuples():
            print(f"  {r.term:36s} {r.coef:+.3f}  [{r.ci_low:+.3f}, {r.ci_high:+.3f}]  p = {r.p_value:.3g}")


def main() -> None:
    results = fit_all(read_visits())
    report(results)
    with closing(sqlite3.connect(DB_PATH)) as conn:
        results.to_sql("model_results", conn, if_exists="replace", index=False)
        conn.commit()
    print(f"\nSaved {len(results)} rows to model_results in {DB_PATH.name}")


if __name__ == "__main__":
    main()
