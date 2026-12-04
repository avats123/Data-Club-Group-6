"""Streamlit dashboard. Run from the repo root:  streamlit run dashboard/app.py

Needs data/swan.db, created by:
    python run_pipeline.py          (tabs 1, 2 and the charts in tab 4)
    python analysis/model.py        (tab 3 and the results in tab 4)
    python analysis/missing_bmd.py  (tab 1, missing-scan check)
"""
import sqlite3
import textwrap
from contextlib import closing
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "swan.db"
RACES = ["Black", "Chinese", "Japanese", "White", "Hispanic"]
BMD_RACES = RACES[:4]                      # no Hispanic scans in the public data
INCOMES = ["<$20k", "$20k-49k", "$50k-99k", "$100k+"]
OUTCOMES = {"spine_bmd": "Spine BMD (g/cm²)", "hip_bmd": "Total hip BMD (g/cm²)"}
MODEL_LABELS = {
    "unadjusted": "1. Race only",
    "ses": "2. + income & insurance",
    "adjusted": "3. + age & BMI",
    "lifestyle": "4. + exercise, calcium, steroids, smoking",
}
V10_LABELS = {
    "unadjusted": "1. Race only",
    "ses": "2. + income & insurance",
    "adjusted": "3. + age & BMI",
    "menopause": "4. + menopausal status",
}
MENO_ORDER = ["Pre/peri", "Natural post", "Surgical post", "Unknown"]

# One distinct color per group, the same in every chart (Okabe-Ito palette: colorblind-safe)
RACE_COLORS = {"Black": "#0072B2", "Chinese": "#E69F00", "Japanese": "#009E73",
               "White": "#CC79A7", "Hispanic": "#D55E00"}
px.defaults.color_discrete_map = RACE_COLORS
MIN_N = 20      # groups smaller than this are flagged as unreliable

st.set_page_config(page_title="Osteoporosis risk and disparities", layout="wide")
st.title("Osteoporosis risk and disparities in midlife women")
st.caption("SWAN baseline (1996–97, 3,302 women) and visit 10 (about 10 years later, 2,245 women). "
           "Raw ICPSR files → our pipeline (extract, transform, validate, load) → SQLite → this dashboard.")

if not DB_PATH.exists():
    st.info("No database yet. Run `python run_pipeline.py` from the repo root, then refresh.")
    st.stop()


@st.cache_data(ttl=60)
def query(sql: str) -> pd.DataFrame:
    with closing(sqlite3.connect(DB_PATH)) as conn:
        return pd.read_sql(sql, conn)


def highlight_small(table: pd.DataFrame):
    """Style a count table so cells below MIN_N stand out."""
    styler = table.style
    fmt = getattr(styler, "map", None) or styler.applymap
    return fmt(lambda n: "background-color: #fde2e2; color: #9b1c1c; font-weight: 600"
               if n < MIN_N else "")


def gap_chart(res: pd.DataFrame, labels: dict, y_label: str):
    """Step chart: one line per group, one step per model, so you can watch each
    group's gap change as controls are added. Error bars are 95% CIs."""
    g = res[res["model"].isin(labels) & res["term"].str.startswith("race: ")].copy()
    g["group"] = g["term"].str.replace("race: ", "", regex=False)
    order = [k for k in labels if k in set(g["model"])]
    step = {k: i for i, k in enumerate(order)}
    nudge = {"Black": -0.07, "Chinese": 0.0, "Japanese": 0.07}   # keep error bars from overlapping
    g["x"] = g["model"].map(step) + g["group"].map(nudge).fillna(0)
    g["model_label"] = g["model"].map(labels)
    g["err_plus"] = g["ci_high"] - g["coef"]
    g["err_minus"] = g["coef"] - g["ci_low"]
    g = g.sort_values(["group", "x"])

    fig = px.line(g, x="x", y="coef", color="group", markers=True,
                  error_y="err_plus", error_y_minus="err_minus",
                  category_orders={"group": ["Black", "Chinese", "Japanese"]},
                  hover_data={"x": False, "model_label": True, "coef": ":.3f", "p_value": ":.3g"},
                  labels={"coef": y_label, "group": "Group", "model_label": "Model",
                          "p_value": "p-value"})
    fig.add_hline(y=0, line_dash="dash", annotation_text="same as White women",
                  annotation_position="bottom right")
    fig.update_traces(line_width=3, marker_size=10)
    fig.update_xaxes(title="Controls added, left to right", tickmode="array",
                     tickvals=list(range(len(order))),
                     ticktext=["<br>".join(textwrap.wrap(labels[k].split(". ", 1)[-1], 18))
                               for k in order])
    table = g.pivot(index="group", columns="model_label", values="coef")[[labels[k] for k in order]]
    return fig, table, int(g["n"].iloc[0]) if len(g) else 0


tables = set(query("SELECT name FROM sqlite_master WHERE type = 'table'")["name"])
has_v10 = bool(query("SELECT COUNT(*) AS n FROM visits WHERE visit = 10")["n"].iloc[0])
outcome = st.sidebar.radio("Bone density measure", list(OUTCOMES), format_func=OUTCOMES.get)
y_label = OUTCOMES[outcome]

e = query("SELECT * FROM visits WHERE visit = 0")
b = e[e["race_label"].isin(BMD_RACES)].dropna(subset=[outcome]).copy()

tab_data, tab_explore, tab_results, tab_v10 = st.tabs(
    ["1. Data & pipeline", "2. Exploration", "3. Results (baseline)", "4. Ten years later"])

# =============================================================== TAB 1
with tab_data:
    st.header("Who has a bone scan")
    counts = query("SELECT * FROM counts_by_race WHERE visit = 0")
    counts["Has spine BMD"] = counts["n_spine_bmd"]
    counts["No spine BMD"] = counts["n"] - counts["n_spine_bmd"]
    long = counts.melt(id_vars="race_label", value_vars=["Has spine BMD", "No spine BMD"],
                       var_name="BMD scan", value_name="Participants")
    st.plotly_chart(
        px.bar(long, x="race_label", y="Participants", color="BMD scan",
               category_orders={"race_label": RACES}, labels={"race_label": "Race/ethnicity"}),
        use_container_width=True)
    st.caption("No Hispanic participants had scans, and about 30% of Black and White women "
               "are missing them, most likely because some study sites didn't do scans.")

    st.header("Were the women without scans different?")
    if "bmd_missing_check" not in tables:
        st.info("Run `python analysis/missing_bmd.py`, then refresh.")
    else:
        mc = query("SELECT * FROM bmd_missing_check").rename(columns={
            "race": "Race", "measure": "Measure", "has_scan": "Has scan",
            "no_scan": "No scan", "p_value": "p-value"})
        st.dataframe(mc.style.format({"Has scan": "{:.1f}", "No scan": "{:.1f}", "p-value": "{:.3g}"}),
                     hide_index=True, use_container_width=True)
        st.caption("Among Black women, those with scans were more likely to be low income, so the "
                   "higher BMD we found isn't explained by wealthier women being scanned.")

    st.header("Data quality after cleaning")
    miss = (e.drop(columns=["visit"]).isna().mean().mul(100).round(1)
              .rename("percent_missing").reset_index().rename(columns={"index": "column"})
              .sort_values("percent_missing"))
    st.plotly_chart(px.bar(miss, x="percent_missing", y="column", orientation="h",
                           labels={"percent_missing": "% missing", "column": ""}),
                    use_container_width=True)
    st.caption("Baseline visit, after the pipeline turned SWAN's −1/−7/−8/−9 codes into blanks. "
               "smoking_now is high because never-smokers weren't asked; smoking_status fixes that.")

    if "pipeline_runs" in tables:
        st.header("Pipeline run history")
        runs = query("SELECT * FROM pipeline_runs ORDER BY run_at DESC, visit")
        st.dataframe(runs.head(20), hide_index=True, use_container_width=True)
        st.caption("Every run of run_pipeline.py adds a row per visit: rows in, women, scans, columns "
                   "and run time. A sudden change between runs would signal a problem upstream.")
    if "pipeline_inputs" in tables:
        st.subheader("Input files used by each run")
        inp = query("SELECT * FROM pipeline_inputs ORDER BY run_at DESC, visit")
        inp["size_MB"] = (inp["size_bytes"] / 1e6).round(2)
        inp["fingerprint"] = inp["sha256"].str[:12]
        st.dataframe(inp[["run_at", "visit", "filename", "size_MB", "fingerprint"]].head(20),
                     hide_index=True, use_container_width=True)
        st.caption("Data lineage: each run records a SHA-256 fingerprint of every raw file. The same "
                   "file always gives the same fingerprint, so a change here means the input data "
                   "changed (for example a new ICPSR release), not the code.")

# =============================================================== TAB 2
with tab_explore:
    st.header("Bone density by race")
    c1, c2 = st.columns(2)
    inc_opts = [x for x in INCOMES if x in set(b["income_label"])]
    ins_opts = sorted(b["insurance_group"].dropna().unique())
    inc_pick = c1.multiselect("Income", inc_opts, default=inc_opts)
    ins_pick = c2.multiselect("Insurance", ins_opts, default=ins_opts)
    f = b[b["income_label"].isin(inc_pick) & b["insurance_group"].isin(ins_pick)]
    st.plotly_chart(
        px.box(f, x="race_label", y=outcome, color="race_label",
               category_orders={"race_label": BMD_RACES},
               labels={"race_label": "Race/ethnicity", outcome: y_label}),
        use_container_width=True)
    means = f.groupby("race_label")[outcome].agg(["count", "mean"]).reindex(BMD_RACES)
    means.columns = ["Women", "Average BMD"]
    st.dataframe(means.style.format({"Average BMD": "{:.3f}"}), use_container_width=True)
    st.caption("Raw averages. Use the filters to compare women with the same income or insurance.")

    st.header("Spread of bone density")
    st.plotly_chart(
        px.histogram(b, x=outcome, color="race_label", barmode="overlay", histnorm="percent",
                     nbins=40, opacity=0.55, category_orders={"race_label": BMD_RACES},
                     labels={outcome: y_label, "race_label": "Race/ethnicity"}),
        use_container_width=True)
    st.caption("Each group scaled to 100%. The groups overlap heavily: a group average "
               "doesn't describe every individual.")

    b["meno_label"] = b["meno_status"].map({5: "Premenopausal", 4: "Early perimenopause"})
    st.plotly_chart(
        px.histogram(b.dropna(subset=["meno_label"]), x=outcome, color="meno_label",
                     barmode="overlay", histnorm="percent", facet_col="race_label",
                     facet_col_wrap=2, nbins=30, opacity=0.55,
                     category_orders={"race_label": BMD_RACES,
                                      "meno_label": ["Premenopausal", "Early perimenopause"]},
                     labels={outcome: y_label, "meno_label": "Menopausal status", "race_label": "Race"}),
        use_container_width=True)
    st.caption("At baseline every woman was premenopausal or in early perimenopause.")

    st.header("Income and insurance by race")

    def percent_by_race(col):
        return (e.dropna(subset=[col]).groupby("race_label")[col]
                 .value_counts(normalize=True).mul(100).rename("percent").reset_index())

    c1, c2 = st.columns(2)
    c1.plotly_chart(
        px.bar(percent_by_race("income_label"), x="race_label", y="percent", color="income_label",
               category_orders={"race_label": RACES, "income_label": INCOMES},
               labels={"race_label": "", "percent": "% of women", "income_label": "Income"}),
        use_container_width=True)
    c2.plotly_chart(
        px.bar(percent_by_race("insurance_group"), x="race_label", y="percent",
               color="insurance_group", category_orders={"race_label": RACES},
               labels={"race_label": "", "percent": "% of women", "insurance_group": "Insurance"}),
        use_container_width=True)
    st.caption("Why we control for income and insurance: the groups differ a lot on both.")

    st.header("Bone density by income, within each race")
    st.plotly_chart(
        px.box(b.dropna(subset=["income_label"]), x="income_label", y=outcome, color="race_label",
               category_orders={"income_label": INCOMES, "race_label": BMD_RACES},
               labels={"income_label": "Income", outcome: y_label, "race_label": "Race"}),
        use_container_width=True)
    st.caption("If income explained the racial gap, the boxes would line up within each income group.")

    st.header("Bone density vs. BMI")
    st.plotly_chart(
        px.scatter(b.dropna(subset=["bmi"]), x="bmi", y=outcome, color="race_label",
                   trendline="ols", opacity=0.35, category_orders={"race_label": BMD_RACES},
                   labels={"bmi": "BMI", outcome: y_label, "race_label": "Race"}),
        use_container_width=True)
    st.caption("Heavier bodies build denser bones, and the groups differ in BMI, which is why "
               "adjusting for BMI shrinks the racial gap.")

# =============================================================== TAB 3
with tab_results:
    if "model_results" not in tables:
        st.info("Run `python analysis/model.py`, then refresh.")
    else:
        r_all = query("SELECT * FROM model_results")
        if "analysis" not in r_all.columns:
            r_all["analysis"] = "baseline"         # results from the older model.py
        r = r_all[r_all["analysis"] == "baseline"]

        st.header("Does income, insurance or lifestyle explain the difference?")
        fig, table, n = gap_chart(r[r["outcome"] == outcome], MODEL_LABELS,
                                  f"Difference vs White women ({y_label})")
        st.plotly_chart(fig, use_container_width=True)
        st.dataframe(table.style.format("{:+.3f}"), use_container_width=True)
        st.markdown(
            f"Each point is how much higher (above the dashed line) or lower (below) a group's bone "
            f"density is than White women's; bars are 95% confidence intervals, and a bar crossing "
            f"the dashed line means no clear difference. Reading left to right adds controls; every "
            f"step uses the same {n:,} women. **The Black line stays flat when income and insurance "
            f"are added, drops only when age and BMI are added, and stays well above zero.** The "
            f"Chinese and Japanese lines rise to about zero at that same step: their lower bone "
            f"density is mostly explained by body size.")

        if "lifestyle" in set(r["model"]):
            st.subheader("Lifestyle factors in model 4")
            lf = r[(r["outcome"] == outcome) & (r["model"] == "lifestyle")
                   & r["term"].str.match(r"exercise|calcium|steroid|smoking")]
            lf = lf[["term", "coef", "ci_low", "ci_high", "p_value"]].rename(columns={
                "term": "Factor", "coef": "Effect on BMD", "ci_low": "95% CI low",
                "ci_high": "95% CI high", "p_value": "p-value"})
            st.dataframe(lf.style.format({"Effect on BMD": "{:+.4f}", "95% CI low": "{:+.4f}",
                                          "95% CI high": "{:+.4f}", "p-value": "{:.3f}"}),
                         hide_index=True, use_container_width=True)
            st.caption("exercise: per step on a 1–6 frequency scale. calcium_100mg: per 100 mg/day of "
                       "supplements; a negative value likely means women with bone concerns take more "
                       "calcium, not that calcium hurts. steroid_ever: ever used vs. never. "
                       "smoking: vs. never smokers.")

        st.header("Does menopause stage change the gap?")
        m = r[(r["outcome"] == outcome) & r["model"].isin(["meno_control", "menopause"])
              & r["term"].str.contains("early peri|race: Black$")]
        m = m[["model", "term", "coef", "ci_low", "ci_high", "p_value"]].rename(columns={
            "model": "Model", "term": "Term", "coef": "Estimate", "ci_low": "95% CI low",
            "ci_high": "95% CI high", "p_value": "p-value"})
        st.dataframe(m.style.format({"Estimate": "{:+.3f}", "95% CI low": "{:+.3f}",
                                     "95% CI high": "{:+.3f}", "p-value": "{:.3f}"}),
                     hide_index=True, use_container_width=True)
        st.caption("meno_control: menopause stage as a control. The Black–White gap is unchanged, and "
                   "early-perimenopausal women have slightly lower BMD (bone loss starting). "
                   "menopause: the “x early peri” rows test whether each group's gap differs by "
                   "stage; p > 0.05 means no clear difference. Tab 4 follows women past menopause.")

# =============================================================== TAB 4
with tab_v10:
    if not has_v10:
        st.info("No visit 10 data yet. Add it to config/visits.csv and rerun the pipeline.")
    else:
        v10 = query("SELECT * FROM visits WHERE visit = 10")
        v10b = v10[v10["race_label"].isin(BMD_RACES)].dropna(subset=[outcome])

        st.header("Where women are in menopause at visit 10")
        mg = (v10.dropna(subset=["meno_group"]).groupby("race_label")["meno_group"]
                 .value_counts(normalize=True).mul(100).rename("percent").reset_index())
        st.plotly_chart(
            px.bar(mg, x="race_label", y="percent", color="meno_group",
                   category_orders={"race_label": BMD_RACES, "meno_group": MENO_ORDER},
                   labels={"race_label": "", "percent": "% of women", "meno_group": "Menopausal status"}),
            use_container_width=True)
        st.caption(f"{len(v10):,} of the 3,302 women were seen at visit 10 (ages "
                   f"{int(v10['age'].min())}–{int(v10['age'].max())}). Most are naturally postmenopausal. "
                   "No Hispanic women remain: their study site stopped follow-up.")

        st.header("Bone density by menopausal status")
        bm = v10b.dropna(subset=["meno_group"])
        n_tab = (bm.pivot_table(index="race_label", columns="meno_group", values=outcome,
                                aggfunc="count")
                   .reindex(index=BMD_RACES, columns=MENO_ORDER).fillna(0).astype(int))
        small = [(race, meno, int(n_tab.loc[race, meno])) for race in n_tab.index
                 for meno in n_tab.columns if 0 < n_tab.loc[race, meno] < MIN_N]
        show_small = st.checkbox(f"Show groups with fewer than {MIN_N} women", value=False)
        if not show_small:
            keep = ~bm.set_index(["race_label", "meno_group"]).index.isin(
                [(race, meno) for race, meno, _ in small])
            bm = bm[keep]
        st.plotly_chart(
            px.box(bm, x="meno_group", y=outcome, color="race_label",
                   category_orders={"meno_group": MENO_ORDER, "race_label": BMD_RACES},
                   labels={"meno_group": "Menopausal status", outcome: y_label, "race_label": "Race"}),
            use_container_width=True)
        if small and not show_small:
            hidden = "; ".join(f"{race} {meno.lower()} (n = {n})" for race, meno, n in small)
            st.warning(f"Hidden because fewer than {MIN_N} women had scans: {hidden}. "
                       "Tick the box above to show them.")
        st.markdown("**Women with a scan in each box** (red = fewer than "
                    f"{MIN_N}, too few to trust)")
        st.dataframe(highlight_small(n_tab), use_container_width=True)
        st.caption("Postmenopausal women have lower bone density in every group, and Black women "
                   "are higher within every menopause group. This chart shows the pattern; the "
                   "regression below tests it while controlling for income, insurance, age and BMI, "
                   "and its confidence intervals account for small groups.")

        if "model_results" not in tables:
            st.info("Run `python analysis/model.py`, then refresh.")
        else:
            r_all = query("SELECT * FROM model_results")
            if "analysis" not in r_all.columns:
                st.info("Rerun `python analysis/model.py` to add the visit 10 results.")
            else:
                r10 = r_all[(r_all["analysis"] == "visit10") & (r_all["outcome"] == outcome)]
                st.header("Does menopause explain the difference?")
                fig, table, n = gap_chart(r10, V10_LABELS, f"Difference vs White women at visit 10 ({y_label})")
                st.plotly_chart(fig, use_container_width=True)
                st.dataframe(table.style.format("{:+.3f}"), use_container_width=True)
                meno = r10[(r10["model"] == "menopause") & r10["term"].str.startswith("meno_group")]
                meno = meno[["term", "coef", "ci_low", "ci_high", "p_value"]].rename(columns={
                    "term": "Menopausal status (vs pre/peri)", "coef": "Effect on BMD",
                    "ci_low": "95% CI low", "ci_high": "95% CI high", "p_value": "p-value"})
                st.dataframe(meno.style.format({"Effect on BMD": "{:+.3f}", "95% CI low": "{:+.3f}",
                                                "95% CI high": "{:+.3f}", "p-value": "{:.3g}"}),
                             hide_index=True, use_container_width=True)
                st.markdown(
                    f"Same {n:,} women in every model. **Controlling for menopausal status doesn't remove "
                    "the Black–White gap.** Being postmenopausal lowers bone density a lot, but Black "
                    "women stay higher within each menopause group. Insurance here is each woman's "
                    "baseline insurance, since it wasn't asked again at visit 10.")

                rr = r_all[(r_all["analysis"] == "visit10_risk") & (r_all["outcome"] == outcome)]
                if len(rr):
                    st.header("Women with at least one osteoporosis risk factor")
                    st.markdown("The group our project proposal asked about: women at visit 10 who "
                                "smoked, had ever used steroids or didn't exercise (at baseline), had "
                                "broken a bone since age 20 or since the last visit, or had a BMI "
                                "under 20.")
                    fig, table, n = gap_chart(rr, V10_LABELS,
                                              f"Difference vs White women, at-risk women ({y_label})")
                    st.plotly_chart(fig, use_container_width=True)
                    st.dataframe(table.style.format("{:+.3f}"), use_container_width=True)
                    if "risk_factors" in tables:
                        rf = query("SELECT * FROM risk_factors").merge(
                            v10[["swanid", "race_label"]], on="swanid")
                        names = {"current_smoker": "Current smoker", "steroid_use": "Ever used steroids",
                                 "no_exercise": "No exercise", "prior_fracture": "Broken bone",
                                 "low_bmi": "BMI under 20", "at_risk": "At least one"}
                        cols = [c for c in names if c in rf.columns]
                        share = (rf[rf["race_label"].isin(BMD_RACES)].groupby("race_label")[cols]
                                   .mean().mul(100).reindex(BMD_RACES).rename(columns=names))
                        st.markdown("**% of women with each risk factor**")
                        st.dataframe(share.style.format("{:.0f}%"), use_container_width=True)
                    st.caption(f"Same {n:,} at-risk women in every step. The Black–White gap holds in "
                               "this group too, so the main finding isn't limited to lower-risk women.")

                st.header("Did any group lose bone faster over 10 years?")
                both = query("SELECT swanid, visit, race_label, spine_bmd, hip_bmd FROM visits "
                             "WHERE visit IN (0, 10)")
                wide = both.pivot_table(index=["swanid", "race_label"], columns="visit",
                                        values=outcome).dropna()
                wide = wide.reset_index()
                wide["change"] = wide[10] - wide[0]
                avg = (wide[wide["race_label"].isin(BMD_RACES)].groupby("race_label")["change"]
                          .agg(["count", "mean"]).reindex(BMD_RACES).reset_index())
                st.plotly_chart(
                    px.bar(avg, x="race_label", y="mean",
                           labels={"race_label": "", "mean": f"Average 10-year change ({y_label})"}),
                    use_container_width=True)
                ch = r_all[(r_all["analysis"] == "change") & (r_all["outcome"] == outcome)
                           & r_all["term"].str.startswith("race: ")]
                ch = ch[["term", "coef", "ci_low", "ci_high", "p_value"]].rename(columns={
                    "term": "Group (vs White)", "coef": "Difference in change", "ci_low": "95% CI low",
                    "ci_high": "95% CI high", "p_value": "p-value"})
                st.dataframe(ch.style.format({"Difference in change": "{:+.3f}", "95% CI low": "{:+.3f}",
                                              "95% CI high": "{:+.3f}", "p-value": "{:.3g}"}),
                             hide_index=True, use_container_width=True)
                st.caption("Bars: raw average change (negative = bone lost). Table: the difference from "
                           "White women after controlling for baseline income, insurance, age, BMI and "
                           "visit 10 menopausal status. Black women lost bone at the same rate as White "
                           "women, so their higher bone density did not erode through menopause.")

                st.header("Who is on osteoporosis medication?")
                med = v10[v10["race_label"].isin(BMD_RACES)].dropna(subset=["osteo_med"]).copy()
                med["on_med"] = med["osteo_med"].eq(2)
                pct = (med.groupby("race_label")["on_med"].agg(["count", "mean"])
                          .reindex(BMD_RACES).reset_index())
                pct["percent"] = pct["mean"] * 100
                pct["label"] = [f"{p:.1f}% of {int(n):,}" for p, n in zip(pct["percent"], pct["count"])]
                st.plotly_chart(
                    px.bar(pct, x="race_label", y="percent", color="race_label", text="label",
                           category_orders={"race_label": BMD_RACES},
                           labels={"race_label": "", "percent": "% on osteoporosis medication"})
                      .update_layout(showlegend=False),
                    use_container_width=True)
                low = med.dropna(subset=["hip_bmd"])
                low = low[low["hip_bmd"] <= low["hip_bmd"].quantile(0.25)]
                low_n = (low.groupby("race_label")["on_med"].agg(["count", "sum"])
                            .reindex(BMD_RACES).fillna(0).astype(int))
                low_n.columns = ["Women in lowest 25% of hip BMD", "On medication"]
                st.markdown("**Among the women with the lowest bone density** (red = fewer than "
                            f"{MIN_N} women, or fewer than 5 on medication: too few to compare)")
                st.dataframe(low_n.style.apply(
                    lambda col: ["background-color: #fde2e2; color: #9b1c1c; font-weight: 600"
                                 if (col.name.startswith("Women") and v < MIN_N)
                                 or (col.name == "On medication" and v < 5) else "" for v in col]),
                    use_container_width=True)
                mr = r_all[(r_all["analysis"] == "osteo_med") & r_all["term"].str.startswith("race: ")]
                mr = mr.pivot(index="term", columns="model", values="coef")
                mr = mr[[c for c in ["raw", "same_bmd", "same_bmd_ses"] if c in mr.columns]]
                mr.columns = [{"raw": "Raw", "same_bmd": "Same hip BMD",
                               "same_bmd_ses": "Same BMD, age, income, insurance"}[c] for c in mr.columns]
                st.dataframe((mr * 100).style.format("{:+.1f}"), use_container_width=True)
                st.caption("Percentage-point difference from White women in the chance of being on "
                           "medication. Black women are less often on medication, but comparing women "
                           "with the same hip bone density the gap mostly disappears: they need it less "
                           "because their bones are denser. The table above shows why the low-bone-density "
                           "comparison is weak: few Black women fall in that group, so these numbers "
                           "can't rule undertreatment in or out.")
