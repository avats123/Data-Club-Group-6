import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import sqlite3

conn = sqlite3.connect("data/swan.db")

df = pd.read_sql_query("SELECT * FROM visits", conn)

numeric_df = df[["age", "bmi", "spine_bmd", "hip_bmd"]]

correlation = numeric_df.corr()

plt.figure(figsize=(12, 8))

sns.heatmap(
    correlation,
    annot=True,
    cmap="coolwarm",
    fmt=".2f",
    vmin=-1,
    vmax=1,
    center=0
)

plt.title("Correlation Between Osteoporosis Risk Factors")
plt.tight_layout()
plt.savefig("correlation_heatmap.png", dpi=300)
plt.show()

conn.close()