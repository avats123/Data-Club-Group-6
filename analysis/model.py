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
5. visit10_risk : the visit 10 models again, only for women with at least one
               osteoporosis risk factor (the group the project proposal asked about):
               current smoker, ever used steroids or no exercise (at baseline),
               broken bone since age 20 or since the last visit, or BMI under 20.
               Each woman's flags are saved to the risk_factors table.

White women, $50k-99k income, private insurance, never smokers and pre/perimenopausal
women are the comparison groups. Models in the same step-by-step series use the same
women, so their race numbers compare fairly.
"""
import re
import sqlite3

import numpy as np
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
LOW_BMI = 20          # BMI below this counts as a risk factor (low body weight)
RISK_LABELS = {
    "current_smoker": "Current smoker", "steroid_use": "Ever used steroids",
    "no_exercise": "No exercise", "prior_fracture": "Broken bone", "low_bmi": f"BMI under {LOW_BMI}",
}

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


def risk_flags(visits: pd.DataFrame) -> pd.DataFrame | None:
    """One row per visit 10 woman: 1/0 for each risk factor (blank if unknown), and
    at_risk = 1 if she has at least one, 0 if she has none of the known ones."""
    base = visits[visits["visit"] == 0].set_index("swanid")
    v10 = visits[visits["visit"] == 10].set_index("swanid")
    if v10.empty:
        return None

    def flag(series, test):
        return test(series).astype(float).where(series.notna())

    flags = pd.DataFrame(index=v10.index)
    if "smoking_status" in base:
        flags["current_smoker"] = flag(base["smoking_status"], lambda x: x.eq("Current"))
    if "steroid_ever" in base:
        flags["steroid_use"] = flag(base["steroid_ever"], lambda x: x.eq(2))
    if "exercise" in base:
        flags["no_exercise"] = flag(base["exercise"], lambda x: x.eq(1))
    fracture = []
    if "fracture_since20" in base:
        fracture.append(flag(base["fracture_since20"], lambda x: x.eq(2)).reindex(v10.index))
    if "fracture_recent" in v10:
        fracture.append(flag(v10["fracture_recent"], lambda x: x.ge(1)))
    if fracture:
        flags["prior_fracture"] = fracture[0] if len(fracture) == 1 else np.fmax(*fracture)
    flags["low_bmi"] = flag(v10["bmi"], lambda x: x.lt(LOW_BMI))
    flags = flags.reindex(v10.index)

    any_yes = flags.eq(1).any(axis=1)
    all_known_no = flags.notna().all(axis=1) & ~any_yes
    flags["at_risk"] = np.where(any_yes, 1.0, np.where(all_known_no, 0.0, np.nan))
    return flags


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


def fit_risk(visits: pd.DataFrame, flags: pd.DataFrame) -> list:
    """Visit 10 models restricted to women with at least one risk factor."""
    data = prepare_visit10(visits)
    data["at_risk"] = data["swanid"].map(flags["at_risk"])
    rows = fit_visit10(data[data["at_risk"] == 1])
    for r in rows:
        r["analysis"] = "visit10_risk"
    return rows


def fit_all(visits: pd.DataFrame, flags: pd.DataFrame | None = None) -> pd.DataFrame:
    rows = fit_baseline(prepare(visits))
    if (visits["visit"] == 10).any():
        rows += fit_visit10(prepare_visit10(visits))
        rows += fit_change(prepare_change(visits))
        rows += fit_meds(prepare_visit10(visits))
        if flags is not None and flags["at_risk"].notna().any():
            rows += fit_risk(visits, flags)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ output
def report(results: pd.DataFrame) -> None:
    show = results[results["term"].str.match(r"race|early peri|meno_group|hip_bmd")]
    for (analysis, outcome, model), g in show.groupby(["analysis", "outcome", "model"], sort=False):
        n, r2 = g["n"].iloc[0], g["r_squared"].iloc[0]
        print(f"\n=== {analysis} | {outcome} | {model} | n = {n}, R^2 = {r2:.3f} ===")
        if analysis == "osteo_med":
            print("difference vs White women in chance of being on medication (0.05 = 5 points)")
        elif analysis == "visit10_risk":
            print("visit 10, women with at least one risk factor only (g/cm^2)")
        elif analysis == "change":
            print("difference vs White women in 10-year BMD change (g/cm^2); + = lost less bone")
        else:
            print("difference vs comparison group (g/cm^2), with 95% CI and p-value")
        for r in g.itertuples():
            print(f"  {r.term:36s} {r.coef:+.3f}  [{r.ci_low:+.3f}, {r.ci_high:+.3f}]  p = {r.p_value:.3g}")


def main() -> None:
    visits = read_visits()
    flags = risk_flags(visits)
    results = fit_all(visits, flags)
    report(results)
    with closing(sqlite3.connect(DB_PATH)) as conn:
        results.to_sql("model_results", conn, if_exists="replace", index=False)
        if flags is not None:
            flags.reset_index().to_sql("risk_factors", conn, if_exists="replace", index=False)
        conn.commit()
    print(f"\nSaved {len(results)} rows to model_results in {DB_PATH.name}")
    if flags is not None:
        n = int(flags["at_risk"].eq(1).sum())
        print(f"Saved risk_factors: {n} of {len(flags)} visit 10 women have at least one risk factor")


if __name__ == "__main__":
    main()
