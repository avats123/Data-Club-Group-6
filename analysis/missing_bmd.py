"""Do women WITHOUT a bone scan differ from women WITH one?

If they do (e.g. lower income), the BMD comparison could be biased.
Run from the repo root (after run_pipeline.py):
    python analysis/missing_bmd.py
"""
import sqlite3
from contextlib import closing
from pathlib import Path

import pandas as pd
from scipy import stats

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "swan.db"


def main() -> None:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        df = pd.read_sql("SELECT * FROM visits WHERE visit = 0", conn)

    df["scan"] = df["spine_bmd"].notna().map({True: "has scan", False: "no scan"})
    df["low_income"] = df["income_label"].eq("<$20k").where(df["income_label"].notna())
    df["uninsured"] = df["insurance_group"].eq("Uninsured").where(df["insurance_group"].notna())

    rows = []
    for race in ["Black", "White"]:
        g = df[df["race_label"] == race]
        has, no = g[g["scan"] == "has scan"], g[g["scan"] == "no scan"]
        for var, label in [("low_income", "% income under $20k"), ("uninsured", "% uninsured")]:
            table = pd.crosstab(g["scan"], g[var].dropna())
            p = stats.chi2_contingency(table)[1]
            rows.append({"race": race, "measure": label,
                         "has_scan": has[var].mean() * 100, "no_scan": no[var].mean() * 100, "p_value": p})
        for var, label in [("age", "mean age"), ("bmi", "mean BMI")]:
            p = stats.ttest_ind(has[var].dropna(), no[var].dropna()).pvalue
            rows.append({"race": race, "measure": label,
                         "has_scan": has[var].mean(), "no_scan": no[var].mean(), "p_value": p})

    out = pd.DataFrame(rows)
    for race, g in out.groupby("race"):
        n_has = ((df["race_label"] == race) & (df["scan"] == "has scan")).sum()
        n_no = ((df["race_label"] == race) & (df["scan"] == "no scan")).sum()
        print(f"\n=== {race} women: {n_has} with scan, {n_no} without ===")
        print(f"  {'':22s} {'has scan':>9s} {'no scan':>9s}   p-value")
        for r in g.itertuples():
            print(f"  {r.measure:22s} {r.has_scan:9.1f} {r.no_scan:9.1f}   {r.p_value:.3g}")

    with closing(sqlite3.connect(DB_PATH)) as conn:
        out.to_sql("bmd_missing_check", conn, if_exists="replace", index=False)
        conn.commit()
    print("\nSaved to bmd_missing_check in swan.db")


if __name__ == "__main__":
    main()
