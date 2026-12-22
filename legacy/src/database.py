import sqlite3
import pandas as pd
from pathlib import Path

# Locate project directories
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

# Read CSV files
sales = pd.read_csv(DATA_DIR / "sales.csv")
stores = pd.read_csv(DATA_DIR / "stores.csv")

# Create database connection
conn = sqlite3.connect(DATA_DIR / "stocklab.db")

# Create database tables
sales.to_sql(
    "sales",
    conn,
    if_exists="replace",
    index=False
)

stores.to_sql(
    "stores",
    conn,
    if_exists="replace",
    index=False
)

print("Database created successfully!")

# Query 1: Total records
query1 = """
SELECT COUNT(*) AS total_records
FROM sales
"""

print("\nTOTAL RECORDS")
print(pd.read_sql_query(query1, conn))

# Query 2: City-wise demand
query2 = """
SELECT
    st.city,
    SUM(s.demand) AS total_demand,
    ROUND(AVG(s.demand), 2) AS average_demand
FROM sales s
JOIN stores st
ON s.store = st.store
GROUP BY st.city
ORDER BY total_demand DESC
"""

print("\nCITY-WISE DEMAND")
print(pd.read_sql_query(query2, conn))

# Query 3: Stock shortages
query3 = """
SELECT
    store,
    COUNT(*) AS shortage_days
FROM sales
WHERE demand > stock
GROUP BY store
ORDER BY shortage_days DESC
"""

print("\nSTOCK SHORTAGES")
print(pd.read_sql_query(query3, conn))

# Query 4: Rank stores
query4 = """
WITH store_sales AS (
    SELECT
        store,
        SUM(demand) AS total_demand
    FROM sales
    GROUP BY store
)
SELECT
    store,
    total_demand,
    RANK() OVER (
        ORDER BY total_demand DESC
    ) AS store_rank
FROM store_sales
"""

print("\nSTORE RANKINGS")
print(pd.read_sql_query(query4, conn))

# Query 5: Previous week demand
query5 = """
SELECT
    store,
    day,
    demand,
    LAG(demand, 7) OVER (
        PARTITION BY store
        ORDER BY day
    ) AS previous_week_demand
FROM sales
WHERE store = 1
ORDER BY day
LIMIT 15
"""

print("\nPREVIOUS WEEK DEMAND")
print(pd.read_sql_query(query5, conn))

# Close connection
conn.close()