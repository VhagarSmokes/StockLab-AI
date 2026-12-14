import pandas as pd
import numpy as np
import joblib

import matplotlib.pyplot as plt
import seaborn as sns

from pathlib import Path

from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import IsolationForest
from sklearn.metrics import silhouette_score

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports"

MODEL_DIR.mkdir(exist_ok=True)
REPORT_DIR.mkdir(exist_ok=True)

# Load dataset
df = pd.read_csv(
    DATA_DIR / "processed_sales.csv"
)

# Separate historical and future records
history = df[df["day"] < 150].copy()
future = df[df["day"] >= 150].copy()

# Store-level feature engineering
store_data = history.groupby("store").agg(
    avg_demand=("demand", "mean"),
    demand_std=("demand", "std"),
    avg_stock=("stock", "mean"),
    shortage_rate=("stockout", "mean"),
    avg_excess=("excess_stock", "mean")
).reset_index()

# Features for clustering
features = [
    "avg_demand",
    "demand_std",
    "avg_stock",
    "shortage_rate",
    "avg_excess"
]

# Standardization
scaler = StandardScaler()

X = scaler.fit_transform(
    store_data[features]
)

# Find a suitable number of clusters
scores = {}

for k in range(2, 6):

    candidate = KMeans(
        n_clusters=k,
        random_state=42,
        n_init=20
    )

    labels = candidate.fit_predict(X)

    scores[k] = silhouette_score(X, labels)

print("\nSILHOUETTE SCORES")

for k, score in scores.items():
    print(f"K = {k}: {score:.4f}")

best_k = max(scores, key=scores.get)

print("\nSelected clusters:", best_k)

# Train final K-Means model
kmeans = KMeans(
    n_clusters=best_k,
    random_state=42,
    n_init=20
)

store_data["cluster"] = kmeans.fit_predict(X)

# Principal Component Analysis
pca = PCA(n_components=2)

components = pca.fit_transform(X)

store_data["PC1"] = components[:, 0]
store_data["PC2"] = components[:, 1]

variance = pca.explained_variance_ratio_.sum()

print(
    "\nPCA variance retained:",
    round(variance * 100, 2),
    "%"
)

# Cluster summary
summary = store_data.groupby("cluster").agg(
    stores=("store", "count"),
    avg_demand=("avg_demand", "mean"),
    avg_stock=("avg_stock", "mean"),
    shortage_rate=("shortage_rate", "mean")
)

print("\nCLUSTER SUMMARY")
print(summary.round(3))

# Anomaly detection
anomaly_features = [
    "demand",
    "stock",
    "promo",
    "weekend",
    "base"
]

isolation = IsolationForest(
    n_estimators=200,
    contamination=0.03,
    random_state=42
)

# Train on historical data
isolation.fit(history[anomaly_features])

# Detect anomalies in future data
future["anomaly"] = isolation.predict(
    future[anomaly_features]
)

future["anomaly_score"] = (
    isolation.decision_function(
        future[anomaly_features]
    )
)

anomalies = future[
    future["anomaly"] == -1
].copy()

print("\nANOMALY DETECTION")

print("Records analysed:", len(future))

print("Anomalies detected:", len(anomalies))

print(
    "Anomaly percentage:",
    round(len(anomalies) / len(future) * 100, 2),
    "%"
)

# Visualizations
sns.set_theme(style="whitegrid")

fig, axes = plt.subplots(
    1, 2,
    figsize=(16, 6)
)

# PCA scatter plot
sns.scatterplot(
    data=store_data,
    x="PC1",
    y="PC2",
    hue="cluster",
    palette="Set1",
    s=180,
    ax=axes[0]
)

for _, row in store_data.iterrows():

    axes[0].annotate(
        f"Store {int(row['store'])}",
        (row["PC1"], row["PC2"]),
        xytext=(5, 5),
        textcoords="offset points",
        fontsize=9
    )

axes[0].set_title("Store Segmentation using PCA")

# Anomaly visualization
sns.scatterplot(
    data=future,
    x="stock",
    y="demand",
    hue="anomaly",
    palette={
        1: "#2563eb",
        -1: "#ef4444"
    },
    ax=axes[1]
)

axes[1].set_title("Inventory Anomaly Detection")

plt.tight_layout()

plt.savefig(
    REPORT_DIR / "unsupervised_dashboard.png",
    dpi=200,
    bbox_inches="tight"
)

plt.close()

# Save datasets
store_data.to_csv(
    DATA_DIR / "store_clusters.csv",
    index=False
)

anomalies.to_csv(
    DATA_DIR / "anomalies.csv",
    index=False
)

future.to_csv(
    DATA_DIR / "anomaly_predictions.csv",
    index=False
)

# Save models
joblib.dump(
    kmeans,
    MODEL_DIR / "kmeans.pkl"
)

joblib.dump(
    scaler,
    MODEL_DIR / "scaler.pkl"
)

joblib.dump(
    pca,
    MODEL_DIR / "pca.pkl"
)

joblib.dump(
    isolation,
    MODEL_DIR / "isolation_forest.pkl"
)

print("\nUnsupervised learning completed!")