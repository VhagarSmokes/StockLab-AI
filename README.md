# StockLab AI

[Open the inventory simulator](https://stocklab-mg-2a7e6.fluffypaver5.chatgpt.site)

How many units should a store reorder when a missed sale costs more than holding extra stock? In **Policy replay**, raise the shortage cost and compare the two order histories. The difference is easiest to see on days when demand jumps.

![Inventory policy replay](https://stocklab-mg-2a7e6.fluffypaver5.chatgpt.site/walkthrough.png)

The sample covers 2,160 simulated store-days across 12 stores. On the held-out data the demand model missed by 6.67 units on average, compared with 10.73 for the baseline. These numbers describe the simulation only.

The Python app also keeps a product ledger. Preview movements before committing them, then ask about a saved SKU or search an indexed document. The original app is in [legacy](legacy).

## Run locally

Use a Python 3.12 virtual environment. From the repository root, run

```sh
python setup_assets.py
python -m pip install -r requirements.txt
python -m uvicorn app:app --port 8001
```

The setup script verifies a [versioned asset pack](https://stocklab-mg-2a7e6.fluffypaver5.chatgpt.site/assets-20fc18e765.zip) with SHA-256. For an offline install, pass the downloaded ZIP path to the script.

Open http://127.0.0.1:8001. The public demo runs in the browser. The local service is for workflows that need a backend. Vapi calls are optional.

[Implementation notes](ENGINEERING.md) · [Checks](VALIDATION.md) · [Voice setup](VOICE.md) · [Deployment](DEPLOY.md)
