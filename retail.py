"""Validate day-indexed stock records and build strictly prior-day features."""

from __future__ import annotations

import math
from statistics import NormalDist

import pandas as pd

KEYS = ["store", "day"]
COLUMNS = ["store", "day", "promo", "weekend", "stock", "demand", "city", "base"]
FEATURES = ["promo", "weekend", "base", "lag_1", "lag_7", "rolling_mean_7"]
RISK = ["stock", *FEATURES]


def clean(raw):
    if not set(COLUMNS).issubset(raw.columns):
        raise ValueError("Required columns: " + ", ".join(COLUMNS))
    if not 1 <= len(raw) <= 50000 or raw.columns.duplicated().any():
        raise ValueError("Expected 1-50000 rows with unique headers.")
    df = raw[COLUMNS].copy()
    df["city"] = df.city.astype("string").str.strip()
    if not df.city.str.fullmatch(r"[A-Za-z][A-Za-z .'-]{0,59}").fillna(False).all():
        raise ValueError("Invalid or missing city.")
    for col in set(COLUMNS) - {"city"}:
        a = pd.to_numeric(df[col], errors="coerce")
        if a.isna().any() or not a.between(0, 10**7).all() or not (a % 1 == 0).all():
            raise ValueError(f"{col} requires finite nonnegative integers.")
        df[col] = a.astype("int64")
    if not df.promo.isin([0, 1]).all() or (df.store < 1).any() or (df.base < 1).any():
        raise ValueError("Invalid store, base or promotion.")
    if not (df.weekend == (df.day % 7 >= 5)).all():
        raise ValueError("Weekend mismatch. Day 0 represents Monday.")
    df["stockout"] = (df.demand > df.stock).astype(int)
    df["shortage"] = (df.demand - df.stock).clip(lower=0)
    df["excess_stock"] = (df.stock - df.demand).clip(lower=0)
    for col in ["stockout", "shortage", "excess_stock"]:
        if (
            col in raw
            and not (pd.to_numeric(raw[col], errors="coerce") == df[col]).all()
        ):
            raise ValueError(f"{col} does not reconcile with demand and stock.")
    df = df.drop_duplicates().sort_values(KEYS).reset_index(drop=True)
    if df.duplicated(KEYS).any():
        raise ValueError("Conflicting store/day records.")
    g = df.groupby("store")
    if (g.city.nunique() > 1).any() or (g.base.nunique() > 1).any():
        raise ValueError("Each store needs a stable city and base.")
    if (g.day.diff().dropna() != 1).any():
        raise ValueError("Missing day in store history. Do not impute zero demand.")
    return df, dict(
        rows=len(df),
        duplicates=len(raw) - len(df),
        stores=int(df.store.nunique()),
        first_day=int(df.day.min()),
        last_day=int(df.day.max()),
        demand=int(df.demand.sum()),
        shortage=int(df.shortage.sum()),
        stockout_rate=float(df.stockout.mean()),
    )


def make_features(df):
    h = df.sort_values(KEYS).copy()
    g = h.groupby("store").demand
    h["lag_1"] = g.shift()
    h["lag_7"] = g.shift(7)
    h["rolling_mean_7"] = g.transform(lambda s: s.shift().rolling(7).mean())
    return h.dropna(subset=FEATURES)


def inventory(history, stock, lead_days=2, service=0.95, in_transit=0, review_days=1):
    """Independent daily demand and fixed lead time. Round only final quantities."""
    if (
        len(history) < 7
        or not 0.5 <= service < 1
        or lead_days < 1
        or min(stock, in_transit, review_days) < 0
    ):
        raise ValueError("Invalid inventory policy or insufficient history.")
    a = history.sort_values("day").tail(30)
    mu = float(a.demand.mean())
    sigma = float(a.demand.std(ddof=1))
    z = NormalDist().inv_cdf(service)

    def target(days):
        return math.ceil(mu * days + z * sigma * math.sqrt(days))

    position = stock + in_transit
    reorder = target(lead_days)
    goal = target(lead_days + review_days)
    return dict(
        days=len(a),
        daily_mean=round(mu, 3),
        daily_sd=round(sigma, 3),
        stock_position=position,
        service=service,
        lead_days=lead_days,
        review_days=review_days,
        safety_stock=math.ceil(z * sigma * math.sqrt(lead_days)),
        reorder_point=reorder,
        target=goal,
        order_quantity=max(0, goal - position) if position <= reorder else 0,
        days_cover=round(position / mu, 2) if mu > 0 else None,
        stockout_days=int(a.stockout.sum()),
        shortage=int(a.shortage.sum()),
    )


def compare_stores(sales, stores, days=30):
    if (
        not 1 <= days <= 90
        or not 1 <= len(stores) <= 12
        or len(stores) != len(set(stores))
    ):
        raise ValueError("Select distinct stores and a period of 1–90 days.")
    end = int(sales.day.max())
    out = []
    for store in stores:
        df = sales[sales.store == store]
        now = df[df.day > end - days]
        prev = df[df.day.between(end - 2 * days + 1, end - days)]
        if len(now) != days or len(prev) != days:
            raise ValueError("Incomplete comparison windows.")
        units = int(now.demand.sum())
        before = int(prev.demand.sum())
        lost = int(now.shortage.sum())
        out.append(
            dict(
                store=store,
                days=days,
                demand=units,
                prior=before,
                shortage=lost,
                fulfilled=units - lost,
                stockout_days=int(now.stockout.sum()),
                stockout_pct=round(100 * now.stockout.mean(), 2),
                growth_pct=round(100 * (units / before - 1), 2) if before else None,
                fill_pct=round(100 * (units - lost) / units, 2) if units else None,
            )
        )
    return out


def replay(history, days=30, under=30, over=10):
    """One-day perishable decisions. Select a stock level from earlier demand only."""
    if not 1 <= days <= 150 or not (0 < under <= 100000 and 0 < over <= 100000):
        raise ValueError("Check the period and unit costs")
    series = history.sort_values("day")
    if (
        len(series) < days + 30
        or series.store.nunique() != 1
        or not (series.day.diff().dropna() == 1).all()
    ):
        raise ValueError("Need one continuous history with a 30-day warm-up")
    demand = series.demand.tolist()
    fraction = under / (under + over)
    rows = []
    for t in range(len(series) - days, len(series)):
        chosen = sorted(demand[t - 30 : t])[math.ceil(fraction * 30) - 1]
        rows.append(
            dict(
                day=int(series.day.iloc[t]),
                demand=demand[t],
                quantile=chosen,
                weekly=demand[t - 7],
                recorded=int(series.stock.iloc[t]),
            )
        )
    total = sum(r["demand"] for r in rows)

    def evaluate(name):
        shortage = sum(max(0, r["demand"] - r[name]) for r in rows)
        excess = sum(max(0, r[name] - r["demand"]) for r in rows)
        return dict(
            shortage=shortage,
            excess=excess,
            fill_pct=round(100 * (1 - shortage / total), 2) if total else None,
            stockout_days=sum(r["demand"] > r[name] for r in rows),
            cost=round(shortage * under + excess * over, 2),
        )

    return dict(
        assumption="Single-day perishable stock, no carryover or order lead time. Recorded is a historical comparator.",
        quantile=fraction,
        units_requested=total,
        under=under,
        over=over,
        policies={k: evaluate(k) for k in ["quantile", "weekly", "recorded"]},
        decisions=rows,
    )
