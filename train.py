"""Rebuild the two retail estimators without loading a pickle or modifying the deployed models."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    brier_score_loss,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from retail import FEATURES, RISK, clean, make_features


def fit(h, cut):
    train = h[h.day < cut]
    test = h[h.day.between(cut, cut + 29)]
    if (
        not len(train)
        or not len(test)
        or train.stockout.nunique() < 2
        or test.stockout.nunique() < 2
    ):
        raise ValueError(
            "Need both stockout classes and nonempty train and test periods."
        )
    demand = RandomForestRegressor(
        min_samples_leaf=5, n_estimators=100, random_state=42, n_jobs=1
    ).fit(train[FEATURES], train.demand)
    risk = make_pipeline(
        StandardScaler(), LogisticRegression(max_iter=1000, random_state=42)
    ).fit(train[RISK], train.stockout)
    p = demand.predict(test[FEATURES])
    q = risk.predict_proba(test[RISK])[:, 1]
    y = test.demand
    truth = test.stockout
    report = dict(
        start=cut,
        train=len(train),
        n=len(test),
        mae=mean_absolute_error(y, p),
        rmse=root_mean_squared_error(y, p),
        r2=r2_score(y, p),
        baseline_lag7_mae=mean_absolute_error(y, test.lag_7),
        auc=roc_auc_score(truth, q),
        precision=precision_score(truth, q >= 0.5, zero_division=0),
        recall=recall_score(truth, q >= 0.5, zero_division=0),
        f1=f1_score(truth, q >= 0.5, zero_division=0),
        brier=brier_score_loss(truth, q),
        confusion=confusion_matrix(truth, q >= 0.5).tolist(),
        store_mae=abs(y - p).groupby(test.store).mean().to_dict(),
    )
    return (
        dict(
            demand_model=demand,
            stockout_model=risk,
            features=FEATURES,
            stockout_features=RISK,
        ),
        report,
        test[["store", "day"]].assign(predicted_demand=p, stockout_probability=q),
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sales", type=Path, default=Path("data/processed_sales.csv"))
    ap.add_argument(
        "--verify",
        action="store_true",
        help="Compare day 150-179 predictions with the bundled reference.",
    )
    opts = ap.parse_args()
    df, quality = clean(pd.read_csv(opts.sales))
    h = make_features(df)
    end = int(df.day.max()) + 1
    report = dict(
        quality=quality,
        seed=42,
        policy="Rolling one-day forecasts with observed prior demand",
        sha256=hashlib.sha256(opts.sales.read_bytes()).hexdigest(),
        sklearn=sklearn.__version__,
        folds=[],
    )
    for cut in (end - 90, end - 60, end - 30):
        models, metrics, pred = fit(h, cut)
        report["folds"].append(metrics)
    if opts.verify:
        for file, key in [
            ("predictions", "predicted_demand"),
            ("stockout_predictions", "stockout_probability"),
        ]:
            ref = pd.read_csv("data/" + file + ".csv")
            both = ref.merge(
                pred,
                on=["store", "day"],
                validate="one_to_one",
                suffixes=["_ref", "_new"],
            )
            if len(both) != len(ref) or len(pred) != len(ref):
                raise ValueError("Reference key mismatch")
            delta = float(abs(both[key + "_ref"] - both[key + "_new"]).max())
            if not np.isfinite(delta) or delta > 1e-8:
                raise ValueError("Reference prediction drift")
            report[key + "_max_abs_diff"] = delta
    out = Path("runs") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    out.mkdir(parents=True)
    pred.to_csv(out / "predictions.csv", index=False)
    for name, m in models.items():
        joblib.dump(m, out / (name + ".pkl"))
    report["artifacts"] = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in out.glob("*.pkl")
    }
    (out / "metrics.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
