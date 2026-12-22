import pandas as pd
import numpy as np
import joblib
import matplotlib.pyplot as plt
import seaborn as sns

from pathlib import Path

from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
    classification_report,
    RocCurveDisplay
)

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

DATA = BASE_DIR / "data"
MODELS = BASE_DIR / "models"
REPORTS = BASE_DIR / "reports"

MODELS.mkdir(exist_ok=True)
REPORTS.mkdir(exist_ok=True)

# Load dataset
df = pd.read_csv(DATA / "processed_sales.csv")

df = df.sort_values(["store", "day"]).copy()

# Feature engineering
df["lag_1"] = (
    df.groupby("store")["demand"].shift(1)
)

df["lag_7"] = (
    df.groupby("store")["demand"].shift(7)
)

df["rolling_mean_7"] = (
    df.groupby("store")["demand"]
    .transform(
        lambda x: x.shift(1).rolling(7).mean()
    )
)

df = df.dropna(
    subset=["lag_1", "lag_7", "rolling_mean_7"]
)

# Input features
features = [
    "stock",
    "promo",
    "weekend",
    "base",
    "lag_1",
    "lag_7",
    "rolling_mean_7"
]

# Binary target
target = "stockout"

# Chronological split
train = df[df["day"] < 120]

validation = df[
    (df["day"] >= 120) &
    (df["day"] < 150)
]

test = df[df["day"] >= 150].copy()

# Classification models
models = {

    "Logistic Regression": make_pipeline(
        StandardScaler(),
        LogisticRegression(
            max_iter=1000,
            random_state=42
        )
    ),

    "Random Forest": RandomForestClassifier(
        n_estimators=200,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=-1
    )
}

results = []

# Train and evaluate
for name, model in models.items():

    model.fit(
        train[features],
        train[target]
    )

    probabilities = model.predict_proba(
        validation[features]
    )[:, 1]

    predictions = (
        probabilities >= 0.5
    ).astype(int)

    results.append({
        "Model": name,

        "Accuracy": accuracy_score(
            validation[target],
            predictions
        ),

        "Precision": precision_score(
            validation[target],
            predictions,
            zero_division=0
        ),

        "Recall": recall_score(
            validation[target],
            predictions,
            zero_division=0
        ),

        "F1": f1_score(
            validation[target],
            predictions,
            zero_division=0
        ),

        "ROC_AUC": roc_auc_score(
            validation[target],
            probabilities
        )
    })

# Compare models
comparison = pd.DataFrame(results)

comparison = comparison.sort_values(
    "ROC_AUC",
    ascending=False
)

print("\nCLASSIFICATION MODEL COMPARISON")

print(
    comparison.round(4).to_string(index=False)
)

# Select best model
best_name = comparison.iloc[0]["Model"]

best_model = models[best_name]

combined = df[df["day"] < 150]

best_model.fit(
    combined[features],
    combined[target]
)

# Final test predictions
probabilities = best_model.predict_proba(
    test[features]
)[:, 1]

predictions = (
    probabilities >= 0.5
).astype(int)

print("\nBEST MODEL:", best_name)

print("\nCLASSIFICATION REPORT")

print(
    classification_report(
        test[target],
        predictions,
        digits=4,
        zero_division=0
    )
)

auc = roc_auc_score(
    test[target],
    probabilities
)

print("Test ROC-AUC:", round(auc, 4))

# Confusion matrix
cm = confusion_matrix(
    test[target],
    predictions,
    labels=[0, 1]
)

print("\nCONFUSION MATRIX")
print(cm)

# Visualizations
fig, axes = plt.subplots(
    1, 2,
    figsize=(14, 6)
)

sns.heatmap(
    cm,
    annot=True,
    fmt="d",
    cmap="Blues",
    xticklabels=["Available", "Stockout"],
    yticklabels=["Available", "Stockout"],
    ax=axes[0]
)

axes[0].set_title("Confusion Matrix")
axes[0].set_xlabel("Predicted")
axes[0].set_ylabel("Actual")

RocCurveDisplay.from_predictions(
    test[target],
    probabilities,
    ax=axes[1]
)

axes[1].set_title("ROC Curve")

plt.tight_layout()

plt.savefig(
    REPORTS / "classification_dashboard.png",
    dpi=200
)

plt.close()

# Save model
joblib.dump(
    best_model,
    MODELS / "stockout_model.pkl"
)

joblib.dump(
    features,
    MODELS / "stockout_features.pkl"
)

# Save predictions
test["stockout_probability"] = probabilities

test["predicted_stockout"] = predictions

test["risk_level"] = np.select(
    [
        probabilities >= 0.70,
        probabilities >= 0.40
    ],
    [
        "High",
        "Medium"
    ],
    default="Low"
)

test.to_csv(
    DATA / "stockout_predictions.csv",
    index=False
)

comparison.to_csv(
    REPORTS / "classification_comparison.csv",
    index=False
)

print("\nRISK DISTRIBUTION")

print(test["risk_level"].value_counts())

print("\nClassification completed successfully!")