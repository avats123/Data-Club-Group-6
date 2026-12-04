"""Correlation heatmaps, one per visit, plus a multicollinearity check.

Run from the repo root (after run_pipeline.py):
    python analysis/heatmap.py

Saves figures/correlation_heatmap_visit0.png and figures/correlation_heatmap_visit10.png.
Each visit gets its own heatmap: mixing visits would count most women twice and make
age look far more important than it is (visit 10 women are 10 years older and mostly
postmenopausal).
"""
import sqlite3
from contextlib import closing
from pathlib import Path

import matplotlib
matplotlib.use("Agg")                       # save files without opening a window
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "swan.db"
OUT_DIR = ROOT / "figures"

PREDICTORS = {
    "age": "Age",
    "bmi": "BMI",
    "income": "Income (1–4)",
    "exercise": "Exercise (1–6)",
    "calcium_supp_mg": "Calcium supplements (mg)",
    "steroid_ever": "Ever used steroids",
}
OUTCOMES = {"spine_bmd": "Spine BMD", "hip_bmd": "Hip BMD"}
THRESHOLD = 0.7                             # rule of thumb for "too correlated"


def main() -> None:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        df = pd.read_sql("SELECT * FROM visits", conn)
    OUT_DIR.mkdir(exist_ok=True)
    labels = {**PREDICTORS, **OUTCOMES}

    for visit, g in df.groupby("visit"):
        # only variables actually measured at this visit
        cols = [c for c in labels if c in g.columns and g[c].notna().any()]
        corr = g[cols].corr()

        plt.figure(figsize=(9, 7.5))
        sns.heatmap(corr.rename(index=labels, columns=labels), annot=True, fmt=".2f",
                    cmap="coolwarm", vmin=-1, vmax=1, center=0, square=True)
        plt.title(f"Correlations at visit {visit} ({len(g):,} women)")
        plt.tight_layout()
        path = OUT_DIR / f"correlation_heatmap_visit{visit}.png"
        plt.savefig(path, dpi=200)
        plt.close()
        print(f"Saved {path.relative_to(ROOT)}")

        # Multicollinearity check: are any two PREDICTORS strongly correlated?
        preds = [c for c in cols if c in PREDICTORS]
        pairs = [(a, b, corr.loc[a, b]) for i, a in enumerate(preds) for b in preds[i + 1:]]
        strong = [p for p in pairs if abs(p[2]) >= THRESHOLD]
        top = max(pairs, key=lambda p: abs(p[2]))
        if strong:
            for a, b, r in strong:
                print(f"  WARNING: {a} and {b} correlated at r = {r:.2f}")
        else:
            print(f"  No predictor pairs above |r| = {THRESHOLD}. Strongest: "
                  f"{top[0]} vs {top[1]} (r = {top[2]:.2f})")


if __name__ == "__main__":
    main()
