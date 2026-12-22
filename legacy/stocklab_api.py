"""Local prediction service for StockLab. Start: python -m uvicorn stocklab_api:app --host 127.0.0.1 --port 8000"""
from pathlib import Path
from functools import lru_cache
from time import perf_counter
import logging
import re
import joblib
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
MODELS = ROOT / "models"
app = FastAPI(title="StockLab AI API", version="1.0.0",
              description="Local retail intelligence on simulated data.")
logger = logging.getLogger("uvicorn.error")

@app.middleware("http")
async def log_request(request: Request, call_next):
    start = perf_counter()
    response = await call_next(request)
    logger.info("%s %s status=%s latency_ms=%.2f", request.method,
                request.url.path, response.status_code, (perf_counter()-start)*1000)
    return response

@lru_cache(maxsize=1)
def sales():
    return pd.read_csv(DATA / "processed_sales.csv")

@lru_cache(maxsize=8)
def model(name):
    # Load only the trusted artifacts produced by our own training scripts.
    return joblib.load(MODELS / (name + ".pkl"))

class ForecastRequest(BaseModel):
    store: int = Field(ge=1, le=12)
    promotion: bool = False
    stock: int = Field(default=60, ge=0, le=10000)

class ReviewRequest(BaseModel):
    review: str = Field(min_length=1, max_length=2000)

@app.get("/health")
def health():
    needed = ["demand_model", "features", "stockout_model", "stockout_features", "sentiment_model"]
    missing = [n for n in needed if not (MODELS / (n+".pkl")).is_file()]
    if missing or not (DATA/"processed_sales.csv").is_file():
        raise HTTPException(503, detail={"missing_models": missing, "data_exists": (DATA/"processed_sales.csv").is_file()})
    return {"status":"ready", "version":app.version, "dataset":"synthetic"}

@app.get("/summary")
def summary():
    df = sales()
    return {"demand":int(df.demand.sum()), "shortage":int(df.shortage.sum()),
            "excess":int(df.excess_stock.sum()), "stockout_rate_percent":round(100*float(df.stockout.mean()),2)}

@app.post("/forecast")
def forecast(request: ForecastRequest):
    h = sales().loc[lambda df: df.store == request.store].sort_values("day")
    if len(h)<7:
        raise HTTPException(404, detail="Store history unavailable")
    day=int(h.day.max())+1
    row=pd.DataFrame([dict(promo=int(request.promotion),weekend=int(day%7>=5),
        base=h.base.iloc[-1],lag_1=h.demand.iloc[-1],lag_7=h.demand.iloc[-7],
        rolling_mean_7=h.demand.tail(7).mean(),stock=request.stock)])
    qty=max(0,round(float(model("demand_model").predict(row[model("features")])[0])))
    risk=float(model("stockout_model").predict_proba(row[model("stockout_features")])[0,1])
    return {"store":request.store,"day":day,"forecast_units":qty,"planned_stock":request.stock,
            "gap_to_forecast":max(0,qty-request.stock),"stockout_probability":round(risk,4),
            "dataset":"synthetic"}

@app.post("/sentiment")
def sentiment(request: ReviewRequest):
    clean=" ".join(re.sub(r"[^a-z0-9\s]"," ",request.review.lower()).split())
    m=model("sentiment_model")
    if not m.named_steps["tfidf"].transform([clean]).nnz:
        raise HTTPException(422, detail="No recognized training vocabulary.")
    probs=m.predict_proba([clean])[0]
    return {"sentiment":str(m.classes_[probs.argmax()]),
            "probabilities":{str(k):round(float(v),4) for k,v in zip(m.classes_,probs)},
            "limitation":"Handcrafted training reviews; probabilities are uncalibrated."}
