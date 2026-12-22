import pandas as pd

from pathlib import Path
from langchain_core.tools import tool

BASE_DIR = Path(__file__).resolve().parent.parent

DATA = BASE_DIR / "data"


def load_data():

    return pd.read_csv(
        DATA / "processed_sales.csv"
    )


@tool
def business_summary() -> dict:
    """Get overall demand, shortage, excess and stockout rate."""

    df = load_data()

    return {
        "total_demand": int(df["demand"].sum()),
        "total_shortage": int(df["shortage"].sum()),
        "excess_inventory": int(df["excess_stock"].sum()),
        "stockout_rate_percent": round(
            float(df["stockout"].mean() * 100), 2
        )
    }


@tool
def city_analysis(city: str) -> dict:
    """Get inventory and demand statistics for a specified city."""

    df = load_data()

    selected = df[
        df["city"].str.lower() == city.strip().lower()
    ]

    if selected.empty:

        return {
            "error": "City not found",
            "available_cities": sorted(
                df["city"].unique().tolist()
            )
        }

    return {
        "city": city,
        "total_demand": int(selected["demand"].sum()),
        "shortage": int(selected["shortage"].sum()),
        "excess": int(selected["excess_stock"].sum()),
        "stockout_rate_percent": round(
            float(selected["stockout"].mean() * 100), 2
        )
    }


@tool
def inventory_cost(
    shortage_cost: float,
    excess_cost: float
) -> dict:
    """Calculate simulated inventory costs in rupees using
    specified per-unit shortage and excess inventory penalties."""

    if shortage_cost < 0 or excess_cost < 0:

        return {
            "error": "Costs must be non-negative"
        }

    df = load_data()

    shortage = int(df["shortage"].sum())

    excess = int(df["excess_stock"].sum())

    shortage_loss = shortage * shortage_cost

    excess_loss = excess * excess_cost

    return {
        "shortage_units": shortage,
        "excess_units": excess,
        "shortage_cost_per_unit": shortage_cost,
        "excess_cost_per_unit": excess_cost,
        "shortage_loss_INR": round(shortage_loss, 2),
        "excess_loss_INR": round(excess_loss, 2),
        "total_simulated_cost_INR": round(
            shortage_loss + excess_loss, 2
        )
    }


@tool
def rank_stores(top_n: int = 5) -> list:
    """Rank stores by total demand from highest to lowest."""

    df = load_data()

    top_n = max(1, min(top_n, 12))

    ranking = (
        df.groupby(["store", "city"])["demand"]
        .sum()
        .reset_index()
        .sort_values("demand", ascending=False)
        .head(top_n)
    )

    return ranking.to_dict(orient="records")


@tool
def promotion_analysis() -> dict:
    """Compare average demand on promotional and normal days."""

    df = load_data()

    promotional = df.loc[
        df["promo"] == 1, "demand"
    ].mean()

    normal = df.loc[
        df["promo"] == 0, "demand"
    ].mean()

    increase = (
        (promotional - normal) / normal
    ) * 100

    return {
        "normal_demand": round(float(normal), 2),
        "promotional_demand": round(
            float(promotional), 2
        ),
        "increase_percent": round(float(increase), 2)
    }


# Register tools
TOOLS = [
    business_summary,
    city_analysis,
    inventory_cost,
    rank_stores,
    promotion_analysis
]


# Test tools independently
if __name__ == "__main__":

    print("\nBUSINESS SUMMARY")
    print(business_summary.invoke({}))

    print("\nDELHI ANALYSIS")
    print(city_analysis.invoke({"city": "Delhi"}))

    print("\nINVENTORY COST")
    print(
        inventory_cost.invoke({
            "shortage_cost": 30,
            "excess_cost": 10
        })
    )

    print("\nTOP 3 STORES")
    print(rank_stores.invoke({"top_n": 3}))

    print("\nPROMOTION ANALYSIS")
    print(promotion_analysis.invoke({}))

    print("\nAll five business tools executed!")