"""Compare document boundaries on a synthetic report made from the supplied excerpts."""

import json
import re
from time import perf_counter
from pathlib import Path

from evaluate import QUERIES
from retrieval import embed, rank


def windows(text, step):
    words = text.split()
    for i in range(0, len(words), step):
        yield " ".join(words[i : i + 95])
        if i + 95 >= len(words):
            break


def recursive(text):
    if len(text.split()) <= 95:
        return [text]
    for marker in ("\n\n", "\n", ". "):
        cuts = [m.start() + len(marker) for m in re.finditer(re.escape(marker), text)]
        cuts = [i for i in cuts if text[:i].strip() and text[i:].strip()]
        if cuts:
            i = min(cuts, key=lambda i: abs(i - len(text) / 2))
            return recursive(text[:i]) + recursive(text[i:])
    return list(windows(text, 80))


def topical(entries):
    vec = embed(entries)
    chunk = entries[0]
    for i, item in enumerate(entries[1:], 1):
        if len(chunk.split()) + len(item.split()) > 95 or vec[i - 1] @ vec[i] < 0.52:
            yield chunk
            chunk = item
        else:
            chunk += " " + item
    yield chunk


def evaluate():
    entries = json.loads(Path("data/knowledge_base.json").read_text())
    report = "\n\n".join(entries)
    results = {}
    for method, fn in [
        ("fixed", lambda: windows(report, 95)),
        ("overlap", lambda: windows(report, 80)),
        ("recursive", lambda: recursive(report)),
        ("semantic", lambda: topical(entries)),
    ]:
        start = perf_counter()
        parts = [" ".join(t.split()) for t in fn()]
        rows = [
            dict(source=str(i), text=text, vector=v)
            for i, (text, v) in enumerate(zip(parts, embed(parts)))
        ]
        build_ms = round(1000 * (perf_counter() - start), 2)
        ranks = []
        for q, i in QUERIES:
            hits = rank(q, rows, "reranked")
            ranks.append(
                next(
                    (k for k, h in enumerate(hits, 1) if entries[i - 1] in h["text"]), 0
                )
            )
        results[method] = dict(
            parts=len(rows),
            total_words=sum(len(s.split()) for s in parts),
            build_ms=build_ms,
            whole_excerpt_first=ranks.count(1),
            whole_excerpt_top3=sum(x > 0 for x in ranks),
            ranks=ranks,
        )
    print(
        json.dumps(
            dict(
                protocol="17 queries from evaluate.py. One synthetic long report, original entry must fit intact. First run includes model initialization. Adjacent semantic cutoff .52. No test of real PDFs.",
                results=results,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    evaluate()
