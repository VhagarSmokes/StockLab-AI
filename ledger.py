"""Daily movement snapshots in integer units and paise. One atomic batch per import."""

from pathlib import Path
from typing import Any
from collections import defaultdict
from datetime import date, timedelta
from contextlib import closing
import csv, io, sqlite3, re, hashlib, os

COLUMNS = "id date store sku opening received sold waste lost cost_paise price_paise threshold".split()
DB = (
    Path(os.environ.get("GENESIS_TEST_DATA", Path(__file__).parent / "private"))
    / "inventory.sqlite3"
)


def parse(raw):
    if len(raw) > 2000000:
        raise ValueError("Use up to 2 MB")
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), strict=True)
    if reader.fieldnames != COLUMNS:
        raise ValueError("Use the exact headers and order from the example CSV.")
    seen: dict[str, dict[str, Any]] = {}
    duplicates = 0
    for i, fields in enumerate(reader, 2):
        r: dict[str, Any] = dict(fields)
        if i > 10001:
            raise ValueError("Use up to 10,000 rows per batch.")
        if None in r or not all(r.values()):
            raise ValueError(f"Row {i} has missing or extra fields.")
        if any(
            not re.fullmatch(r"[a-zA-Z0-9][\w.-]{0,39}", r[k], re.ASCII)
            for k in ("id", "sku", "store")
        ):
            raise ValueError(f"Invalid ID at row {i}")
        if date.fromisoformat(r["date"]).isoformat() != r["date"]:
            raise ValueError("Use YYYY-MM-DD")
        for k in COLUMNS[4:]:
            if not re.fullmatch("[0-9]{1,8}", r[k]):
                raise ValueError(f"Row {i} requires whole nonnegative {k}.")
            r[k] = int(r[k])
        if (
            r["cost_paise"] <= 0
            or r["opening"] + r["received"] < r["sold"] + r["waste"]
        ):
            raise ValueError(f"Row {i} has an invalid cost or negative closing stock.")
        if r["id"] in seen:
            if seen[r["id"]] != r:
                raise ValueError("Conflicting transaction ID.")
            duplicates += 1
        seen[r["id"]] = r
    if not seen:
        raise ValueError("Empty import")
    return list(seen.values()), duplicates


def calculate(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["store"], r["sku"]].append(r)
    result = []
    for (store, sku), records in sorted(groups.items()):
        last = None
        closing_stock = 0
        daily = 0
        cogs = 0
        revenue = 0
        for r in sorted(records, key=lambda x: x["date"]):
            day = date.fromisoformat(r["date"])
            if last and ((day - last).days != 1 or closing_stock != r["opening"]):
                raise ValueError(
                    f"{store} / {sku} requires consecutive dates and matching closing and next opening stock."
                )
            closing_stock = r["opening"] + r["received"] - r["sold"] - r["waste"]
            daily += (closing_stock + r["opening"]) * r["cost_paise"] / 2
            cogs += r["sold"] * r["cost_paise"]
            revenue += r["sold"] * r["price_paise"]
            last = day
        if last is None:
            raise ValueError("No movement dates found")
        sold = sum(x["sold"] for x in records)
        lost = sum(x["lost"] for x in records)
        result.append(
            dict(
                store=store,
                sku=sku,
                through=last.isoformat(),
                days=len(records),
                closing=closing_stock,
                low_stock=closing_stock <= r["threshold"],
                sold=sold,
                lost_units=lost,
                sales_INR=round(revenue / 100, 2),
                unmet_value_INR=round(
                    sum(x["lost"] * x["price_paise"] for x in records) / 100, 2
                ),
                turnover=round(cogs * len(records) / daily, 4) if daily else None,
                fill_pct=round(100 * sold / (sold + lost), 2) if sold + lost else None,
            )
        )
    return result


def process(raw=None, commit=False, db=None):
    db = db or DB
    if raw is None and not db.exists():
        return {"products": [], "rows": 0}
    new, duplicates = parse(raw) if raw is not None else ([], 0)
    db.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
    with closing(sqlite3.connect(db, timeout=5)) as con, con:
        con.row_factory = sqlite3.Row
        con.execute("BEGIN IMMEDIATE")
        con.execute(
            "CREATE TABLE IF NOT EXISTS movement(id TEXT PRIMARY KEY,date TEXT NOT NULL, store TEXT NOT NULL, sku TEXT NOT NULL,opening INTEGER,received INTEGER,sold INTEGER,waste INTEGER,lost INTEGER,cost_paise INTEGER,price_paise INTEGER,threshold INTEGER, UNIQUE(store,sku,date),CHECK(opening+received>=sold+waste))"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS batches(id INTEGER PRIMARY KEY, at_utc TEXT DEFAULT CURRENT_TIMESTAMP, sha TEXT, rows INTEGER)"
        )
        added = 0
        for row in new:
            old = con.execute(
                "SELECT * FROM movement WHERE id=?", (row["id"],)
            ).fetchone()
            if old:
                if dict(old) != row:
                    raise ValueError("A saved ID conflicts with this row.")
                duplicates += 1
                continue
            con.execute(
                "INSERT INTO movement VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                tuple(row[k] for k in COLUMNS),
            )
            added += 1
        count = con.execute("SELECT COUNT(*) FROM movement").fetchone()[0]
        if count > 50000:
            raise ValueError("Local movement cap exceeded.")
        products = calculate(con.execute("SELECT * FROM movement"))
        if len(products) > 500:
            raise ValueError("Use at most 500 product and store combinations.")
        if commit and added:
            con.execute(
                "INSERT INTO batches(sha,rows) VALUES(?,?)",
                (hashlib.sha256(raw).hexdigest(), added),
            )
        elif not commit:
            con.rollback()
        return dict(
            rows=count,
            added=added,
            duplicates=duplicates,
            products=products,
            committed=commit,
        )
