import pandas as pd
import json

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATA = BASE_DIR / "data"

# Load business datasets
df = pd.read_csv(DATA / "processed_sales.csv")

predictions = pd.read_csv(DATA / "predictions.csv")

clusters = pd.read_csv(DATA / "store_clusters.csv")

anomalies = pd.read_csv(DATA / "anomalies.csv")

# Create knowledge collection
knowledge = []

# Overall business performance
knowledge.append(
    f"StockLab contains simulated retail data from "
    f"{df['store'].nunique()} stores across "
    f"{df['city'].nunique()} cities over "
    f"{df['day'].nunique()} days. "
    f"Total demand is {df['demand'].sum():,} units. "
    f"Total shortage is {df['shortage'].sum():,} units. "
    f"Total excess inventory is "
    f"{df['excess_stock'].sum():,} units. "
    f"Stockout rate is "
    f"{df['stockout'].mean()*100:.2f}%."
)

# City-wise knowledge
for city, group in df.groupby("city"):

    knowledge.append(
        f"City: {city}. "
        f"Total demand: {group['demand'].sum():,} units. "
        f"Total shortage: {group['shortage'].sum():,} units. "
        f"Stockout rate: "
        f"{group['stockout'].mean()*100:.2f}%."
    )

# City ranking
ranking = (
    df.groupby("city")["demand"]
    .sum()
    .sort_values(ascending=False)
)

knowledge.append(
    "City demand ranking from highest to lowest: "
    + ", ".join(
        f"{city}: {value:,} units"
        for city, value in ranking.items()
    )
)

# Store-wise knowledge
for store, group in df.groupby("store"):

    knowledge.append(
        f"Store {store} is located in "
        f"{group['city'].iloc[0]}. "
        f"Average daily demand is "
        f"{group['demand'].mean():.2f} units. "
        f"Average daily stock is "
        f"{group['stock'].mean():.2f} units. "
        f"Stockout rate is "
        f"{group['stockout'].mean()*100:.2f}%."
    )

# Promotion analysis
promo = df.loc[df["promo"] == 1, "demand"].mean()

normal = df.loc[df["promo"] == 0, "demand"].mean()

increase = (promo / normal - 1) * 100

knowledge.append(
    f"Average promotional demand is {promo:.2f} units. "
    f"Average normal demand is {normal:.2f} units. "
    f"Promotional demand is {increase:.2f}% higher "
    f"in this simulated dataset."
)

# Machine learning performance
mae = (
    predictions["demand"]
    - predictions["predicted_demand"]
).abs().mean()

baseline = (
    predictions["demand"]
    - predictions["lag_7"]
).abs().mean()

improvement = (1 - mae / baseline) * 100

knowledge.append(
    f"The selected demand forecasting model "
    f"achieved a test MAE of {mae:.3f} units. "
    f"The weekly baseline MAE was {baseline:.3f}. "
    f"Forecast error reduction was {improvement:.2f}%."
)

# Unsupervised learning
knowledge.append(
    f"K-Means identified "
    f"{clusters['cluster'].nunique()} store clusters. "
    f"Isolation Forest detected {len(anomalies)} "
    f"potential anomalies in the test period."
)

# Save knowledge base
with open(
    DATA / "knowledge_base.json",
    "w",
    encoding="utf-8"
) as file:

    json.dump(
        knowledge,
        file,
        indent=4,
        ensure_ascii=False
    )

print("Knowledge base created successfully!")

print("Total knowledge documents:", len(knowledge))

print("\nSample knowledge:")

print(knowledge[0])