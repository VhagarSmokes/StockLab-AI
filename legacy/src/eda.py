import sqlite3
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

from pathlib import Path
from scipy.stats import ttest_ind

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
REPORT_DIR = BASE_DIR / "reports"

REPORT_DIR.mkdir(exist_ok=True)

# Connect to database
conn = sqlite3.connect(DATA_DIR / "stocklab.db")

# Extract data using SQL
query = """
SELECT
    s.*,
    st.city,
    st.base
FROM sales s
JOIN stores st
ON s.store = st.store
"""

df = pd.read_sql_query(query, conn)

conn.close()

# Data quality checks
print("\nDATASET INFORMATION")
print(df.shape)

print("\nMISSING VALUES")
print(df.isnull().sum())

print("\nDUPLICATE RECORDS")
print(df.duplicated().sum())

print("\nSTATISTICAL SUMMARY")
print(df.describe().round(2))

# Feature engineering
df["shortage"] = (
    df["demand"] - df["stock"]
).clip(lower=0)

df["excess_stock"] = (
    df["stock"] - df["demand"]
).clip(lower=0)

df["stockout"] = (
    df["demand"] > df["stock"]
).astype(int)

# Business KPIs
print("\nBUSINESS INSIGHTS")

print("Total Demand:", df["demand"].sum())

print("Total Shortage:", df["shortage"].sum())

print("Total Excess:", df["excess_stock"].sum())

print(
    "Stockout Rate:",
    round(df["stockout"].mean() * 100, 2),
    "%"
)

# Visualization settings
sns.set_theme(style="whitegrid")

fig, axes = plt.subplots(
    2, 2, figsize=(16, 10)
)

# Chart 1: City-wise demand
city_demand = (
    df.groupby("city")["demand"]
    .sum()
    .sort_values(ascending=False)
)

city_demand.plot(
    kind="bar",
    ax=axes[0, 0],
    color="#2563eb",
    rot=0
)

axes[0, 0].set_title("Total Demand by City")
axes[0, 0].set_ylabel("Units")

# Chart 2: Daily demand trend
daily_demand = df.groupby("day")["demand"].sum()

daily_demand.plot(
    ax=axes[0, 1],
    color="#059669"
)

axes[0, 1].set_title("Daily Demand Trend")
axes[0, 1].set_ylabel("Units")

# Chart 3: Promotion impact
sns.boxplot(
    data=df,
    x="promo",
    y="demand",
    ax=axes[1, 0],
    color="#93c5fd"
)

axes[1, 0].set_title("Promotion Impact")
axes[1, 0].set_xlabel("0 = Normal | 1 = Promotion")

# Chart 4: Correlation heatmap
correlation = df[
    ["demand", "stock", "promo", "weekend", "base"]
].corr()

sns.heatmap(
    correlation,
    annot=True,
    cmap="coolwarm",
    fmt=".2f",
    ax=axes[1, 1]
)

axes[1, 1].set_title("Correlation Heatmap")

plt.tight_layout()

plt.savefig(
    REPORT_DIR / "eda_dashboard.png",
    dpi=200
)

plt.close()

# Hypothesis testing
promo_demand = df.loc[
    df["promo"] == 1, "demand"
]

normal_demand = df.loc[
    df["promo"] == 0, "demand"
]

t_stat, p_value = ttest_ind(
    promo_demand,
    normal_demand,
    equal_var=False
)

print("\nHYPOTHESIS TESTING")

print(
    "Average promotional demand:",
    round(promo_demand.mean(), 2)
)

print(
    "Average normal demand:",
    round(normal_demand.mean(), 2)
)

print("T-statistic:", round(t_stat, 4))
print("P-value:", p_value)

if p_value < 0.05:
    print("Statistically significant difference detected")
else:
    print("Insufficient evidence of a difference")

# Save processed dataset
df.to_csv(
    DATA_DIR / "processed_sales.csv",
    index=False
)

print("\nEDA completed successfully!")
print("Dashboard saved in reports folder.")