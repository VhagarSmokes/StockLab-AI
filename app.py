"""StockLab web service. Run with python -m uvicorn app:app --reload."""

import os, secrets
from operations import router
import csv
import hashlib
import io
import json
import logging
import re
import time
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

import numpy as np
import pandas as pd
from fastapi import Body, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from bundle import BUNDLE_ID, verified
from retail import COLUMNS, clean, inventory, compare_stores, replay
from workflow import build

ROOT = Path(__file__).resolve().parent
log = logging.getLogger("uvicorn.error")


def ready():
    try:
        return verified(ROOT)
    except Exception as exc:
        log.error("Bundle validation failed (%s)", type(exc).__name__)
        raise HTTPException(
            503, "Dataset or model bundle unavailable. Restore the verified release."
        ) from exc


@asynccontextmanager
async def lifespan(app):
    try:
        ready()
    except HTTPException:
        pass
    yield


app = FastAPI(title="StockLab", version="2.0.0", lifespan=lifespan)


app.include_router(router)


@app.middleware("http")
async def checks(request: Request, call_next):
    start = time.perf_counter()
    if request.url.hostname not in {"localhost", "127.0.0.1", "::1", "testserver"}:
        return JSONResponse({"detail": "Local hosts only."}, 403)
    key = os.getenv("STOCKLAB_API_KEY", "")
    if (
        key
        and request.url.path.startswith("/api/")
        and request.url.path not in ("/api/live", "/api/health")
        and not secrets.compare_digest(
            request.headers.get("x-api-key", "").encode(), key.encode()
        )
    ):
        return JSONResponse({"detail": "Operator key required."}, 401)
    if request.method == "POST":
        limit = (
            2_000_000
            if request.url.path in ("/api/import", "/api/documents", "/api/movements")
            else 16384
        )
        try:
            size = int(request.headers.get("content-length", "-1"))
        except ValueError:
            size = -1
        if size < 0 or request.headers.get("transfer-encoding"):
            return JSONResponse({"detail": "Known body length required."}, 411)
        if size > limit:
            return JSONResponse({"detail": "Payload too large."}, 413)
        if request.headers.get("origin", str(request.base_url).rstrip("/")) != str(
            request.base_url
        ).rstrip("/"):
            return JSONResponse({"detail": "Same origin required."}, 403)
    result = await call_next(request)
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["X-Frame-Options"] = "DENY"
    result.headers["Cache-Control"] = "no-store"
    log.info(
        json.dumps(
            dict(
                method=request.method,
                status=result.status_code,
                ms=round(1000 * (time.perf_counter() - start), 2),
            )
        )
    )
    return result


def frame(name):
    return ready()["data/" + name + ".csv"]


def report(name):
    return ready()["reports/" + name + ".csv"]


def model(name):
    return ready()["models/" + name + ".pkl"]


def records(df):
    return json.loads(df.to_json(orient="records", double_precision=6))


def summary(df):
    return dict(
        demand=int(df.demand.sum()),
        shortage=int(df.shortage.sum()),
        excess=int(df.excess_stock.sum()),
        stockout_rate=float(df.stockout.mean()),
        store_days=len(df),
    )


@app.get("/api/health")
def health():
    ready()
    return {
        "status": "ready",
        "dataset": "synthetic",
        "version": app.version,
        "bundle": BUNDLE_ID,
    }


@app.get("/api/live")
def live():
    return {"status": "alive", "version": app.version}


@app.get("/api/summary")
def totals():
    return summary(frame("processed_sales"))


@app.get("/api/dashboard")
def dashboard():
    ready()
    return Response(_dashboard_bytes(BUNDLE_ID), media_type="application/json")


@lru_cache(maxsize=1)
def _dashboard_bytes(bundle_id):
    return JSONResponse(_dashboard()).body


def _dashboard():
    sales = frame("processed_sales")
    p = frame("predictions")
    r = frame("stockout_predictions")
    deep = frame("deep_learning_predictions").merge(
        p[["store", "day", "predicted_demand"]],
        on=["store", "day"],
        validate="one_to_one",
    )
    err = p.demand - p.predicted_demand
    from sklearn.metrics import roc_auc_score

    return {
        "summary": summary(sales),
        "sales": records(sales),
        "forecasts": records(p),
        "risk": records(r),
        "deep": records(deep),
        "clusters": records(frame("store_clusters")),
        "anomalies": records(frame("anomaly_predictions")),
        "metrics": {
            "mae": float(err.abs().mean()),
            "rmse": float(np.sqrt((err**2).mean())),
            "baseline_mae": float((p.demand - p.lag_7).abs().mean()),
            "auc": float(roc_auc_score(r.stockout, r.stockout_probability)),
        },
        "reports": {
            n: records(report(n))
            for n in (
                "model_comparison",
                "classification_comparison",
                "deep_learning_comparison",
                "sentiment_results",
            )
        },
    }


class Strict(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


class Forecast(Strict):
    store: int = Field(ge=1, le=12)
    promotion: bool = False
    stock: int = Field(default=60, ge=0, le=10000)


@app.post("/api/forecast")
def forecast(req: Forecast):
    h = frame("processed_sales").query("store == @req.store").sort_values("day")
    if len(h) < 7:
        raise HTTPException(404, "Store history unavailable")
    day = int(h.day.max()) + 1
    row = dict(
        promo=int(req.promotion),
        weekend=int(day % 7 >= 5),
        base=float(h.base.iloc[-1]),
        lag_1=float(h.demand.iloc[-1]),
        lag_7=float(h.demand.iloc[-7]),
        rolling_mean_7=float(h.demand.tail(7).mean()),
        stock=req.stock,
    )
    x = pd.DataFrame([row])
    qty = max(0, round(float(model("demand_model").predict(x[model("features")])[0])))
    risk = float(
        model("stockout_model").predict_proba(x[model("stockout_features")])[0, 1]
    )
    return {
        "store": req.store,
        "day": day,
        "forecast": qty,
        "stock": req.stock,
        "gap": max(0, qty - req.stock),
        "risk": round(risk, 4),
        "inputs": row,
    }


class Policy(Strict):
    store: int = Field(ge=1, le=12)
    stock: int = Field(ge=0, le=100000)
    lead_days: int = Field(default=2, ge=1, le=90)
    review_days: int = Field(default=1, ge=0, le=60)
    in_transit: int = Field(default=0, ge=0, le=100000)
    service: float = Field(default=0.95, ge=0.5, le=0.9999)


@app.post("/api/inventory")
def policy(req: Policy):
    sales = frame("processed_sales")
    return inventory(
        sales[sales.store == req.store], **req.model_dump(exclude={"store"})
    )


class StoreWindow(Strict):
    stores: list[Annotated[int, Field(ge=1, le=12)]] = Field(
        min_length=1, max_length=12
    )
    days: int = Field(default=30, ge=1, le=90)


@app.post("/api/compare")
def compare(req: StoreWindow):
    try:
        return {
            "stores": compare_stores(frame("processed_sales"), req.stores, req.days)
        }
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


class Replay(Strict):
    store: int = Field(ge=1, le=12)
    days: int = Field(default=30, ge=1, le=150)
    under: float = Field(default=30, gt=0, le=100000)
    over: float = Field(default=10, gt=0, le=100000)


@app.post("/api/backtest")
def backtest(req: Replay):
    """Compare stock policies day by day using only prior demand for each decision."""
    history = frame("processed_sales")
    return replay(history[history.store == req.store], req.days, req.under, req.over)


class Review(Strict):
    review: str = Field(min_length=1, max_length=2000)


@app.post("/api/sentiment")
def sentiment(req: Review):
    clean = " ".join(re.sub(r"[^a-z0-9\s]", " ", req.review.lower()).split())
    m = model("sentiment_model")
    if not m.named_steps["tfidf"].transform([clean]).nnz:
        raise HTTPException(
            422, "No recognized training vocabulary. Try a longer English review."
        )
    prob = m.predict_proba([clean])[0]
    return {
        "label": str(m.classes_[prob.argmax()]),
        "probabilities": dict(zip(map(str, m.classes_), map(float, prob))),
    }


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    return JSONResponse(
        {
            "detail": "Check the supplied fields and their limits.",
            "fields": [list(e["loc"]) for e in exc.errors()[:12]],
        },
        422,
    )


@app.get("/api/sales")
def sales_detail(
    store: int | None = Query(None, ge=1, le=12),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
):
    x = frame("processed_sales")
    if store is not None:
        x = x[x.store == store]
    return dict(
        rows=records(x.iloc[offset : offset + limit]), total=len(x), offset=offset
    )


@app.post("/api/import")
def preview(payload: Annotated[bytes, Body(media_type="text/csv")], request: Request):
    if (
        request.headers.get("content-type", "").partition(";")[0].strip().lower()
        != "text/csv"
    ):
        raise HTTPException(415, "Send raw UTF-8 text/csv.")
    try:
        text = payload.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError()
        reader = csv.reader(io.StringIO(text), strict=True)
        head = next(reader, [])
        if (
            len(set(head)) != len(head)
            or not 1 <= len(head) <= 16
            or set(head) - set(COLUMNS + ["stockout", "shortage", "excess_stock"])
        ):
            raise HTTPException(
                422, "Duplicate, empty or unknown headers. Use the example CSV."
            )
        body: list[list[str]] = []
        for fields in reader:
            if len(fields) != len(head) or len(body) >= 50000:
                raise ValueError()
            body.append(fields)
    except (ValueError, csv.Error) as exc:
        raise HTTPException(
            422, "Check UTF-8 encoding, column count and the 50,000 row limit."
        ) from exc
    try:
        df, quality = clean(pd.DataFrame(body, columns=head))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    report: list[dict[str,object]] = []
    for sid, history in df.groupby("store"):
        if len(report) >= 200:
            break
        last = history.iloc[-1]
        row = dict(
            store=int(sid),
            city=str(last.city),
            days=len(history),
            day=int(last.day) + 1,
            last_stock=int(last.stock),
        )
        if len(history) >= 7:
            rule = inventory(history, stock=int(last.stock))
            row.update(
                demand_lag7=int(history.demand.iloc[-7]),
                reorder_point=rule["reorder_point"],
                order_quantity=rule["order_quantity"],
            )
        else:
            row.update(demand_lag7=None, reorder_point=None, order_quantity=None)
        report.append(row)
    return dict(
        quality=quality,
        sha256=hashlib.sha256(payload).hexdigest(),
        stores=report,
        persisted=False,
    )


class Question(Strict):
    question: str = Field(min_length=3, max_length=400)
    store: int | None = Field(default=None, ge=1, le=12)
    mode: Literal["sales", "documents", "ledger"] = "sales"
    stock: int = Field(default=60, ge=0, le=10000)
    promo: bool = False


class Answer(Strict):
    synthesis: dict | None = None
    answer: str
    route: str
    trace: list[str]
    hits: list[dict]
    supported: bool
    result: dict | None
    bundle: str
    ms: float


workflow = build(
    ready, lambda **x: forecast(Forecast(**x)), lambda **x: policy(Policy(**x))
)


@app.post("/api/ask", response_model=Answer)
def ask(req: Question):
    if len(req.question.strip()) < 3:
        raise HTTPException(422, "Enter a question.")
    ready()
    t = time.perf_counter()
    try:
        state = workflow.invoke(req.model_dump(), {"recursion_limit": 6})
    except HTTPException:
        raise
    except Exception as exc:
        log.error("Question workflow unavailable (%s)", type(exc).__name__)
        raise HTTPException(
            503, "Evidence unavailable. Check local encoder and index."
        ) from exc
    return Answer(
        answer=state["answer"],
        synthesis=state.get("synthesis"),
        route=state["route"],
        trace=state["trace"],
        hits=state.get("hits", []),
        supported=state["supported"],
        result=state.get("result"),
        bundle=BUNDLE_ID,
        ms=round((time.perf_counter() - t) * 1000, 2),
    )


@app.get("/")
def home():
    from fastapi.responses import FileResponse

    return FileResponse(ROOT / "assets/index.html")


app.mount("/assets", StaticFiles(directory=ROOT / "assets", html=True), name="site")
