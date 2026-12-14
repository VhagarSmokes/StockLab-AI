import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import joblib

from pathlib import Path

# Page configuration
st.set_page_config(
    page_title="StockLab AI",
    page_icon="📊",
    layout="wide"
)

BASE_DIR = Path(__file__).resolve().parent

DATA = BASE_DIR / "data"
MODELS = BASE_DIR / "models"
REPORTS = BASE_DIR / "reports"

# Load datasets
df = pd.read_csv(DATA / "processed_sales.csv")

predictions = pd.read_csv(
    DATA / "predictions.csv"
)

clusters = pd.read_csv(
    DATA / "store_clusters.csv"
)

anomalies = pd.read_csv(
    DATA / "anomaly_predictions.csv"
)

comparison = pd.read_csv(
    REPORTS / "model_comparison.csv"
)

# Load trained model
model = joblib.load(
    MODELS / "demand_model.pkl"
)

features = joblib.load(
    MODELS / "features.pkl"
)

# Sidebar
st.sidebar.title("📊 StockLab AI")

st.sidebar.caption(
    "Retail Intelligence Platform"
)

page = st.sidebar.radio(
    "Navigation",
    [
        "Executive Dashboard",
        "Demand Forecasting",
        "ML Performance",
        "Store Segmentation",
        "Anomaly Detection"
    ]
)

st.sidebar.divider()

st.sidebar.success("Data loaded")

st.sidebar.caption(
    "Synthetic retail dataset"
)

# Executive Dashboard
if page == "Executive Dashboard":

    st.title("Retail Intelligence Dashboard")

    st.caption(
        "Monitor demand, inventory and operational performance"
    )

    cities = st.multiselect(
        "Select Cities",
        sorted(df["city"].unique()),
        default=sorted(df["city"].unique())
    )

    filtered = df[df["city"].isin(cities)]

    if filtered.empty:
        st.warning("Select at least one city.")
        st.stop()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Demand",
        f"{filtered['demand'].sum():,}"
    )

    c2.metric(
        "Total Shortage",
        f"{filtered['shortage'].sum():,}"
    )

    c3.metric(
        "Excess Inventory",
        f"{filtered['excess_stock'].sum():,}"
    )

    c4.metric(
        "Stockout Rate",
        f"{filtered['stockout'].mean()*100:.2f}%"
    )

    st.divider()

    daily = filtered.groupby("day")[
        ["demand", "stock"]
    ].sum().reset_index()

    fig = px.line(
        daily,
        x="day",
        y=["demand", "stock"],
        title="Demand vs Available Inventory",
        color_discrete_sequence=[
            "#6366f1",
            "#10b981"
        ]
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    left, right = st.columns(2)

    with left:

        city_data = filtered.groupby(
            "city"
        )["demand"].sum().reset_index()

        fig = px.bar(
            city_data,
            x="city",
            y="demand",
            color="city",
            title="City-wise Demand"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    with right:

        fig = px.box(
            filtered,
            x="promo",
            y="demand",
            color="promo",
            title="Promotion Impact"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

    st.download_button(
        "Download filtered dataset",
        filtered.to_csv(index=False),
        "stocklab_data.csv",
        "text/csv"
    )

# Demand Forecasting
elif page == "Demand Forecasting":

    st.title("AI Demand Forecasting")

    st.write(
        "Predict next-day demand using the trained model."
    )

    store = st.selectbox(
        "Select Store",
        sorted(df["store"].unique())
    )

    history = df[
        df["store"] == store
    ].sort_values("day")

    base = history["base"].iloc[0]

    next_day = int(history["day"].max()) + 1

    weekend = int(next_day % 7 >= 5)

    promo = st.toggle(
        "Promotion planned?"
    )

    stock = st.number_input(
        "Planned inventory",
        min_value=0,
        value=60
    )

    st.write("Forecast day:", next_day)

    st.write(
        "Weekend:",
        "Yes" if weekend else "No"
    )

    if st.button(
        "Predict Demand",
        type="primary"
    ):

        inputs = pd.DataFrame([{
            "promo": int(promo),
            "weekend": weekend,
            "base": base,
            "lag_1": history["demand"].iloc[-1],
            "lag_7": history["demand"].iloc[-7],
            "rolling_mean_7":
                history["demand"].tail(7).mean()
        }])

        prediction = model.predict(
            inputs[features]
        )[0]

        predicted = max(
            0, round(float(prediction))
        )

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Predicted Demand",
            predicted
        )

        c2.metric(
            "Expected Shortage",
            max(0, predicted - stock)
        )

        c3.metric(
            "Expected Excess",
            max(0, stock - predicted)
        )

        if predicted > stock:

            st.warning(
                f"Forecast exceeds inventory by "
                f"{predicted-stock} units."
            )

        else:

            st.success(
                "Planned stock covers forecast demand."
            )

    fig = px.line(
        history.tail(30),
        x="day",
        y="demand",
        title="Previous 30 Days Demand"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

# Machine learning performance
elif page == "ML Performance":

    st.title("Machine Learning Performance")

    st.subheader("Validation Results")

    st.dataframe(
        comparison.round(4),
        use_container_width=True
    )

    fig = px.bar(
        comparison,
        x="Model",
        y="MAE",
        color="Model",
        title="Model Comparison — Lower MAE is Better"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Final Test Results")

    errors = (
        predictions["demand"] -
        predictions["predicted_demand"]
    )

    mae = errors.abs().mean()

    rmse = np.sqrt(
        (errors ** 2).mean()
    )

    baseline = (
        predictions["demand"] -
        predictions["lag_7"]
    ).abs().mean()

    improvement = (
        1 - mae / baseline
    ) * 100

    c1, c2, c3 = st.columns(3)

    c1.metric("Test MAE", f"{mae:.3f}")

    c2.metric("Test RMSE", f"{rmse:.3f}")

    c3.metric(
        "Error Reduction",
        f"{improvement:.2f}%"
    )

    store = st.selectbox(
        "Select Store",
        sorted(predictions["store"].unique())
    )

    selected = predictions[
        predictions["store"] == store
    ].sort_values("day")

    fig = px.line(
        selected,
        x="day",
        y=["demand", "predicted_demand"],
        title="Actual vs Predicted Demand"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

# Store Segmentation
elif page == "Store Segmentation":

    st.title("Store Segmentation")

    st.caption(
        "K-Means clustering and PCA"
    )

    clusters["cluster"] = (
        clusters["cluster"].astype(str)
    )

    fig = px.scatter(
        clusters,
        x="PC1",
        y="PC2",
        color="cluster",
        hover_data=[
            "store",
            "avg_demand",
            "shortage_rate"
        ],
        size="avg_demand",
        title="Store Clusters"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.dataframe(
        clusters.round(3),
        use_container_width=True
    )

# Anomaly Detection
elif page == "Anomaly Detection":

    st.title("Anomaly Detection")

    anomalies["Status"] = np.where(
        anomalies["anomaly"] == -1,
        "Anomaly",
        "Normal"
    )

    flagged = anomalies[
        anomalies["anomaly"] == -1
    ]

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Records Analysed",
        len(anomalies)
    )

    c2.metric(
        "Potential Anomalies",
        len(flagged)
    )

    c3.metric(
        "Anomaly Rate",
        f"{len(flagged)/len(anomalies)*100:.2f}%"
    )

    fig = px.scatter(
        anomalies,
        x="stock",
        y="demand",
        color="Status",
        color_discrete_map={
            "Normal": "#10b981",
            "Anomaly": "#ef4444"
        },
        hover_data=["store", "day"],
        title="Unusual Inventory Patterns"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.subheader("Flagged Records")

    st.dataframe(
        flagged,
        use_container_width=True
    )