"""Frozen smoke benchmark. Small author-labelled queries, not independent validation."""

import json
import math
import time

import numpy as np

from app import Question, ask, ready
from retrieval import catalog, rank

QUERIES = [
    ("What is the simulated total shortage?", 1),
    ("Overall stockout rate across all 12 stores?", 1),
    ("How much demand was there in Jaipur?", 4),
    ("Pune city shortage", 5),
    ("Which city has the most demand?", 6),
    ("Which cities lead the demand ranking?", 6),
    ("Delhi total stockout rate", 3),
    ("Total units requested in Chennai", 2),
    ("Where is store 7 located?", 13),
    ("Average stock at store 11", 17),
    ("Average daily demand for store 1", 7),
    ("Demand on promotion days vs normal days", 19),
    ("Are promotional sales higher?", 19),
    ("How accurate was the demand forecasting model?", 20),
    ("What is the weekly baseline MAE?", 20),
    ("What did the Isolation Forest detect?", 21),
    ("How many store clusters were identified?", 21),
]
NEGATIVE = [
    "Who is the CEO?",
    "What is the weather tomorrow?",
    "What is the capital of France?",
    "What is the total revenue?",
    "How many suppliers are there?",
    "What is the melting point of copper?",
]
TOOLS = [
    ("Forecast demand tomorrow at store 3", "forecast"),
    ("Reorder point for store 5", "inventory"),
    ("Stockout risk tomorrow for store 1", "forecast"),
    ("Safety stock at store 4", "inventory"),
    ("Average demand in Pune", "retrieve"),
    ("Forecast demand tomorrow", "clarify"),
    ("Demand in store 99", "clarify"),
]


def measure(ranks, k):
    hits = [r for r in ranks if 0 < r <= k]
    n = len(ranks)
    return dict(
        hit_rate=len(hits) / n,
        precision=len(hits) / n / k,
        recall=len(hits) / n,
        mrr=sum(1 / r for r in hits) / n,
        ndcg=sum(1 / math.log2(r + 1) for r in hits) / n,
    )


def main():
    t = time.perf_counter()
    docs = catalog(tuple(ready()["knowledge"]))
    report = dict(
        documents=len(docs),
        query_count=len(QUERIES),
        k=3,
        init_ms=(time.perf_counter() - t) * 1000,
        protocol="Unfiltered ranking, one relevant excerpt per query, warm index, serial CPU. Each variant computes both signals. No independent test population.",
    )
    for variant in ["lexical", "dense", "hybrid", "reranked"]:
        runs = []
        for q, i in QUERIES:
            start = time.perf_counter()
            result = rank(q, docs, variant)
            ids = [e["source"] for e in result]
            expected = f"K{i:02d}"
            runs.append(
                dict(
                    query=q,
                    expected=expected,
                    ids=ids,
                    rank=ids.index(expected) + 1 if expected in ids else 0,
                    ms=(time.perf_counter() - start) * 1000,
                )
            )
        report[variant] = dict(
            **measure([r["rank"] for r in runs], 3),
            p95_ms=float(np.percentile([r["ms"] for r in runs], 95)),
            cases=runs,
        )
    calls = [ask(Question(question=q)) for q, _ in QUERIES]
    report["top_source_correct"] = sum(
        bool(a.hits and a.hits[0]["source"] == f"K{i:02d}")
        for a, (_, i) in zip(calls, QUERIES)
    )
    expected_facts = [
        "8,859",
        "38.80%",
        "27,611",
        "2,217",
        "Chennai: 37,900",
        "Pune: 36,113",
        "38.33%",
        "37,900",
        "Jaipur",
        "79.22",
        "36.36",
        "57.62",
        "22.69%",
        "6.672",
        "10.733",
        "8 potential anomalies",
        "2 store clusters",
    ]
    checks = []
    for a, (q, i), fact in zip(calls, QUERIES, expected_facts, strict=True):
        cites = (a.synthesis or {}).get("citations", [])
        supported = bool(cites) and all(
            any(
                c["source"] == h["source"]
                and c["page"] == h["page"]
                and c["version"] == h["version"]
                and c["quote"] in h["text"]
                and c["quote"] in a.answer
                for h in a.hits
            )
            for c in cites
        )
        checks.append(
            dict(
                query=q,
                fact=fact,
                fact_match=fact in a.answer,
                citation=bool(cites) and all(c["source"] == f"K{i:02d}" for c in cites),
                verbatim_support=supported,
                answer=a.answer,
            )
        )
    report["answers"] = {
        "scope": "Exact fact presence, quote containment and expected source only. These proxies do not certify semantic faithfulness.",
        "cases": checks,
        **{
            k: sum(x[k] for x in checks)
            for k in ("fact_match", "citation", "verbatim_support")
        },
    }
    report["abstained"] = {q: not ask(Question(question=q)).supported for q in NEGATIVE}
    report["routing"] = {
        q: ask(Question(question=q)).route == tool for q, tool in TOOLS
    }
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
