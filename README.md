# StockLab AI

**[Open StockLab AI ↗](https://stocklab-ai-seven.vercel.app)** · [How it works](docs/methods.md) · [Tests](docs/testing.md)

A demand forecast and ordering simulator for perishable inventory. Compare missed sales with the cost of milk left on the shelf.

![StockLab AI dashboard](docs/stocklab.png)

## Forecasting demand

The simulation covers 12 stores over 180 days (2,160 store-days). On the held-out period, using demand from the same weekday last week gave a mean absolute error of **10.73 units**. The random forest brought that down to **6.67 units**.

Open **Policy replay** to test a different ordering rule. Pick a store, hold waste cost fixed and raise shortage cost. Compare the daily orders and total cost using the same demand history.

For a small, checkable example, preview [movements.csv](assets/movements.csv) in **Product ledger**. Delhi-1 ends with three units of milk. It filled 55 of 60 units requested, a 91.67% fill rate.

## Run locally

From a Python 3.12 virtual environment, run

```sh
python setup_assets.py
python -m pip install -r requirements.txt
python -m uvicorn app:app --port 8001
```

Open http://127.0.0.1:8001.

[Voice setup](docs/voice.md) · [Deployment](docs/deployment.md)
