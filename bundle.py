"""Fail closed on missing or modified required files before loading serialized estimators."""

import hashlib
import io
import json
from pathlib import Path
from threading import Lock

import joblib
import pandas as pd

from retail import FEATURES, RISK, clean

FILES = json.loads(Path(__file__).with_name("release.json").read_text())
BUNDLE_ID = hashlib.sha256(json.dumps(FILES, sort_keys=True).encode()).hexdigest()
_lock = Lock()
_current = None


def _stamp(root):
    stamps = []
    for path in FILES:
        s = (root / path).stat()
        stamps.append((s.st_size, s.st_mtime_ns, s.st_ctime_ns))
    return (str(root), tuple(stamps))


def verified(root):
    global _current
    with _lock:
        key = _stamp(root)
        if _current and _current[0] == key:
            return _current[1]
        raw = {}
        for name, digest in FILES.items():
            content = (root / name).read_bytes()
            if hashlib.sha256(content).hexdigest() != digest:
                raise ValueError("Bundle checksum mismatch")
            raw[name] = content
        data = {
            n: pd.read_csv(io.BytesIO(b)) for n, b in raw.items() if n.endswith(".csv")
        }
        sales, _ = clean(data["data/processed_sales.csv"])
        if sales.store.nunique() != 12 or len(sales) != 2160:
            raise ValueError("Unexpected sales coverage")
        for n, b in raw.items():
            if n.endswith(".pkl"):
                data[n] = joblib.load(io.BytesIO(b))
        if (
            data["models/features.pkl"] != FEATURES
            or data["models/stockout_features.pkl"] != RISK
        ):
            raise ValueError("Incorrect feature manifest")
        for n, fields in [("demand", FEATURES), ("stockout", RISK)]:
            m = data[f"models/{n}_model.pkl"]
            if list(m.feature_names_in_) != fields:
                raise ValueError("Model input schema mismatch")
            if hasattr(m, "n_jobs"):
                m.n_jobs = 1
        data["models/sentiment_model.pkl"].predict_proba(["fresh"])
        data["knowledge"] = json.loads(raw["data/knowledge_base.json"])
        _current = key, data
        return data
