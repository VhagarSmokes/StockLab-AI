import pandas as pd
import numpy as np
import joblib

from pathlib import Path

from sklearn.linear_model import LinearRegression

from sklearn.tree import DecisionTreeRegressor

from sklearn.ensemble import (
    RandomForestRegressor,
    GradientBoostingRegressor
)

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
MODEL_DIR = BASE_DIR / "models"
REPORT_DIR = BASE_DIR / "reports"

MODEL_DIR.mkdir(exist_ok=True)
REPORT_DIR.mkdir(exist_ok=True)

# Load processed dataset
df = pd.read_csv(
    DATA_DIR / "processed_sales.csv"
)

# Sort data chronologically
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

# Remove rows without sufficient history
df = df.dropna(
    subset=["lag_1", "lag_7", "rolling_mean_7"]
)

# Input features
features = [
    "promo",
    "weekend",
    "base",
    "lag_1",
    "lag_7",
    "rolling_mean_7"
]

# Target variable
target = "demand"

# Chronological split
train = df[df["day"] < 120]

validation = df[
    (df["day"] >= 120) &
    (df["day"] < 150)
]

test = df[df["day"] >= 150]

print("Training records:", len(train))
print("Validation records:", len(validation))
print("Testing records:", len(test))

# Define ML models
models = {
    "Linear Regression": LinearRegression(),

    "Decision Tree": DecisionTreeRegressor(
        max_depth=8,
        random_state=42
    ),

    "Random Forest": RandomForestRegressor(
        n_estimators=100,
        min_samples_leaf=5,
        random_state=42,
        n_jobs=-1
    ),

    "Gradient Boosting": GradientBoostingRegressor(
        n_estimators=100,
        learning_rate=0.05,
        max_depth=3,
        random_state=42
    )
}

# Train and compare models
results = []

for name, model in models.items():

    print("\nTraining:", name)

    model.fit(
        train[features],
        train[target]
    )

    predictions = model.predict(
        validation[features]
    )

    mae = mean_absolute_error(
        validation[target],
        predictions
    )

    rmse = np.sqrt(
        mean_squared_error(
            validation[target],
            predictions
        )
    )

    r2 = r2_score(
        validation[target],
        predictions
    )

    results.append({
        "Model": name,
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2
    })

# Compare validation results
results_df = pd.DataFrame(results)

results_df = results_df.sort_values("MAE")

print("\nMODEL COMPARISON")
print(results_df.round(4).to_string(index=False))

# Select best model
best_name = results_df.iloc[0]["Model"]

best_model = models[best_name]

# Retrain using training and validation data
combined = df[df["day"] < 150]

best_model.fit(
    combined[features],
    combined[target]
)

# Final testing
test_predictions = best_model.predict(
    test[features]
)

test_mae = mean_absolute_error(
    test[target],
    test_predictions
)

test_rmse = np.sqrt(
    mean_squared_error(
        test[target],
        test_predictions
    )
)

test_r2 = r2_score(
    test[target],
    test_predictions
)

# Baseline prediction
baseline_mae = mean_absolute_error(
    test[target],
    test["lag_7"]
)

improvement = (
    (baseline_mae - test_mae)
    / baseline_mae
) * 100

print("\nBEST MODEL:", best_name)

print("Test MAE:", round(test_mae, 3))
print("Test RMSE:", round(test_rmse, 3))
print("Test R2:", round(test_r2, 4))

print("Baseline MAE:", round(baseline_mae, 3))

print(
    "Error reduction:",
    round(improvement, 2),
    "%"
)

# Save trained model
joblib.dump(
    best_model,
    MODEL_DIR / "demand_model.pkl"
)

# Save feature names
joblib.dump(
    features,
    MODEL_DIR / "features.pkl"
)

# Save comparison report
results_df.to_csv(
    REPORT_DIR / "model_comparison.csv",
    index=False
)

# Save predictions
output = test.copy()

output["predicted_demand"] = test_predictions

output["prediction_error"] = (
    output["demand"] -
    output["predicted_demand"]
)

output.to_csv(
    DATA_DIR / "predictions.csv",
    index=False
)

print("\nModel training completed successfully!")