import numpy as np
import pandas as pd
from pathlib import Path

# Setup random generator
rng = np.random.default_rng(42)

# Create store information
stores = pd.DataFrame({
    "store": range(1, 13),
    "city": np.repeat(
        ["Delhi", "Pune", "Jaipur", "Chennai"], 3
    ),
    "base": [
        32, 48, 71, 40, 63, 75,
        29, 46, 60, 37, 67, 82
    ]
})

# Create empty list
records = []

# Generate 180 days of data
for day in range(180):

    for s in stores.itertuples():

        promo = int(rng.random() < 0.3)

        weekend = int(day % 7 >= 5)

        expected_demand = s.base * (
            1
            + 0.22 * weekend
            + 0.25 * promo
            + 0.09 * np.sin(day / 9)
        )

        demand = rng.poisson(expected_demand)

        stock = round(
            s.base * 1.18 + rng.normal(0, 6)
        )

        records.append([
            s.store,
            day,
            promo,
            weekend,
            stock,
            demand
        ])

# Convert into DataFrame
df = pd.DataFrame(records, columns=[
    "store",
    "day",
    "promo",
    "weekend",
    "stock",
    "demand"
])

# Create data directory
data_dir = Path(__file__).resolve().parent.parent / "data"
data_dir.mkdir(exist_ok=True)

# Save CSV files
df.to_csv(data_dir / "sales.csv", index=False)

stores.to_csv(data_dir / "stores.csv", index=False)

# Display results
print("Dataset generated successfully!")
print(df.head(10))
print("Dataset shape:", df.shape)