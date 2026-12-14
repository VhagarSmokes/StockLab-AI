import torch
import torch.nn as nn
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from pathlib import Path
from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

# Reproducibility
torch.manual_seed(42)
np.random.seed(42)

torch.set_num_threads(2)

# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

DATA = BASE_DIR / "data"
MODELS = BASE_DIR / "models"
REPORTS = BASE_DIR / "reports"

MODELS.mkdir(exist_ok=True)
REPORTS.mkdir(exist_ok=True)

# Load dataset
df = pd.read_csv(DATA / "processed_sales.csv")

df = df.sort_values(["store", "day"])

# Create sequences
X = []
y = []
days = []
stores = []

WINDOW = 7

for store, group in df.groupby("store"):

    demand = group["demand"].to_numpy()

    day_values = group["day"].to_numpy()

    for i in range(WINDOW, len(demand)):

        X.append(demand[i-WINDOW:i])

        y.append(demand[i])

        days.append(day_values[i])

        stores.append(store)

# Convert to NumPy arrays
X = np.array(X, dtype=np.float32)
y = np.array(y, dtype=np.float32)

days = np.array(days)
stores = np.array(stores)

# Chronological split
train_mask = days < 120

val_mask = (days >= 120) & (days < 150)

test_mask = days >= 150

# Normalize using training statistics only
mean = float(y[train_mask].mean())
std = float(y[train_mask].std())

X_scaled = (X - mean) / std
y_scaled = (y - mean) / std

# Convert arrays to PyTorch tensors
X_tensor = torch.tensor(
    X_scaled,
    dtype=torch.float32
).unsqueeze(-1)

y_tensor = torch.tensor(
    y_scaled,
    dtype=torch.float32
).unsqueeze(-1)

X_train = X_tensor[train_mask]
y_train = y_tensor[train_mask]

X_val = X_tensor[val_mask]
y_val = y_tensor[val_mask]

X_test = X_tensor[test_mask]
y_test = y[test_mask]

print("Training shape:", X_train.shape)
print("Validation shape:", X_val.shape)
print("Testing shape:", X_test.shape)

# -----------------------------------
# CNN ARCHITECTURE
# -----------------------------------

class DemandCNN(nn.Module):

    def __init__(self):

        super().__init__()

        self.network = nn.Sequential(

            nn.Conv1d(
                in_channels=1,
                out_channels=16,
                kernel_size=3
            ),

            nn.ReLU(),

            nn.Conv1d(
                in_channels=16,
                out_channels=32,
                kernel_size=3
            ),

            nn.ReLU(),

            nn.Flatten(),

            nn.Linear(32 * 3, 32),

            nn.ReLU(),

            nn.Linear(32, 1)
        )

    def forward(self, x):

        x = x.transpose(1, 2)

        return self.network(x)


# -----------------------------------
# RNN ARCHITECTURE
# -----------------------------------

class DemandRNN(nn.Module):

    def __init__(self):

        super().__init__()

        self.rnn = nn.RNN(
            input_size=1,
            hidden_size=32,
            num_layers=2,
            batch_first=True
        )

        self.output = nn.Linear(32, 1)

    def forward(self, x):

        sequence, hidden = self.rnn(x)

        last_output = sequence[:, -1, :]

        return self.output(last_output)


# -----------------------------------
# TRAINING FUNCTION
# -----------------------------------

def train_model(model, name, epochs=100):

    criterion = nn.MSELoss()

    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=0.003
    )

    train_losses = []
    val_losses = []

    best_loss = float("inf")

    checkpoint = MODELS / f"{name}.pth"

    for epoch in range(epochs):

        model.train()

        # Forward propagation
        predictions = model(X_train)

        loss = criterion(
            predictions,
            y_train
        )

        # Backpropagation
        optimizer.zero_grad()

        loss.backward()

        optimizer.step()

        train_losses.append(loss.item())

        # Validation
        model.eval()

        with torch.no_grad():

            val_predictions = model(X_val)

            val_loss = criterion(
                val_predictions,
                y_val
            ).item()

        val_losses.append(val_loss)

        # Save best checkpoint
        if val_loss < best_loss:

            best_loss = val_loss

            torch.save(
                {
                    "model_state": model.state_dict(),
                    "mean": mean,
                    "std": std,
                    "window": WINDOW
                },
                checkpoint
            )

        if (epoch + 1) % 10 == 0:

            print(
                f"{name} | Epoch {epoch+1}/{epochs}"
                f" | Train Loss: {loss.item():.5f}"
                f" | Val Loss: {val_loss:.5f}"
            )

    # Restore best model
    saved = torch.load(
        checkpoint,
        weights_only=True
    )

    model.load_state_dict(
        saved["model_state"]
    )

    model.eval()

    with torch.no_grad():

        output = model(X_test)

        output = output.numpy().flatten()

        # Reverse normalization
        output = output * std + mean

    mae = mean_absolute_error(
        y_test,
        output
    )

    rmse = np.sqrt(
        mean_squared_error(
            y_test,
            output
        )
    )

    r2 = r2_score(
        y_test,
        output
    )

    print(f"\n{name} RESULTS")

    print("MAE:", round(mae, 4))
    print("RMSE:", round(rmse, 4))
    print("R2:", round(r2, 4))

    return {
        "Model": name,
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2
    }, output, train_losses, val_losses


# -----------------------------------
# TRAIN BOTH MODELS
# -----------------------------------

print("\nTRAINING CNN")

cnn = DemandCNN()

cnn_result, cnn_pred, cnn_train, cnn_val = (
    train_model(cnn, "CNN")
)

print("\nTRAINING RNN")

rnn = DemandRNN()

rnn_result, rnn_pred, rnn_train, rnn_val = (
    train_model(rnn, "RNN")
)

# Compare models
results = pd.DataFrame([
    cnn_result,
    rnn_result
])

print("\nDEEP LEARNING COMPARISON")

print(results.round(4).to_string(index=False))

results.to_csv(
    REPORTS / "deep_learning_comparison.csv",
    index=False
)

# Save predictions
predictions = pd.DataFrame({
    "store": stores[test_mask],
    "day": days[test_mask],
    "actual": y_test,
    "CNN": cnn_pred,
    "RNN": rnn_pred
})

predictions.to_csv(
    DATA / "deep_learning_predictions.csv",
    index=False
)

# -----------------------------------
# VISUALIZATION
# -----------------------------------

fig, axes = plt.subplots(
    1, 3,
    figsize=(18, 5)
)

axes[0].plot(
    cnn_train,
    label="Training"
)

axes[0].plot(
    cnn_val,
    label="Validation"
)

axes[0].set_title("CNN Learning Curve")
axes[0].set_xlabel("Epoch")
axes[0].set_ylabel("MSE Loss")
axes[0].legend()

axes[1].plot(
    rnn_train,
    label="Training"
)

axes[1].plot(
    rnn_val,
    label="Validation"
)

axes[1].set_title("RNN Learning Curve")
axes[1].set_xlabel("Epoch")
axes[1].set_ylabel("MSE Loss")
axes[1].legend()

# Store 1 comparison
sample = predictions[
    predictions["store"] == 1
]

axes[2].plot(
    sample["day"],
    sample["actual"],
    label="Actual",
    color="black"
)

axes[2].plot(
    sample["day"],
    sample["CNN"],
    label="CNN"
)

axes[2].plot(
    sample["day"],
    sample["RNN"],
    label="RNN"
)

axes[2].set_title("Store 1 Demand Forecast")
axes[2].set_xlabel("Day")
axes[2].set_ylabel("Demand")
axes[2].legend()

plt.tight_layout()

plt.savefig(
    REPORTS / "deep_learning_dashboard.png",
    dpi=200
)

plt.close()

print("\nDeep learning completed successfully!")