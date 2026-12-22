import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

import app
import documents
from evaluate import measure
from retail import clean, inventory, make_features


class Pipelines(unittest.TestCase):
    def test_import(self):
        raw = Path("data/processed_sales.csv").read_bytes()
        with TestClient(app.app) as c:
            post = lambda b: c.post(
                "/api/import", content=b, headers={"content-type": "text/csv"}
            )
            r = post(raw)
            self.assertEqual(r.status_code, 200, r.text[:100])
            self.assertEqual(r.json()["quality"]["rows"], 2160)
            self.assertEqual(r.json()["quality"]["demand"], 132349)
            self.assertEqual(len(r.json()["stores"]), 12)
            head, a, d = (raw.splitlines()[i] for i in (0,1,25))
            self.assertEqual(
                post(b"\n".join([head, a, a])).json()["quality"]["duplicates"], 1
            )
            for case in [
                b"\n".join(rows)
                for rows in [
                    [head, a, d],
                    [head, a, a.replace(b"Delhi", b"Pune")],
                    [head, a.replace(b"31", b"-4")],
                    [head, a + b",1"],
                    [head + b",store", a + b",1"],
                ]
            ]:
                self.assertEqual(post(case).status_code, 422)
            self.assertEqual(c.get("/api/sales?limit=3&store=4").json()["total"], 180)
            self.assertEqual(
                c.post(
                    "/api/forecast",
                    json={"store": 3},
                    headers={"origin": "https://other.invalid"},
                ).status_code,
                403,
            )
            self.assertEqual(c.get("/api/sales?limit=300").status_code, 422)
            self.assertEqual(post(b"x" * 2000001).status_code, 413)

    def test_no_future_leakage(self):
        sales, _ = clean(app.frame("processed_sales"))
        old = make_features(sales)
        sales.loc[sales.day >= 122, "demand"] += 500
        new = make_features(sales)
        for k in ["lag_1", "rolling_mean_7", "lag_7"]:
            self.assertTrue(
                old.loc[old.day <= 122, k].equals(new.loc[new.day <= 122, k])
            )

    def test_policy(self):
        sales = app.frame("processed_sales").iloc[:30].copy()
        sales["demand"] = 10
        self.assertEqual(inventory(sales, 4)["order_quantity"], 26)
        self.assertEqual(inventory(sales, 4, in_transit=17)["order_quantity"], 0)
        sales["demand"] = 0
        self.assertIsNone(inventory(sales, 0)["days_cover"])

    def test_docs(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            db = root / "db"
            p = root / "policy.txt"
            p.write_text("Deliver within 3 days.")
            self.assertEqual(documents.replace("policy", p, 2, db), 1)
            self.assertEqual(documents.replace("policy", p, 2, db), 0)
            self.assertEqual(documents.index(1, db), [])
            self.assertEqual(documents.index(None, db), [])
            row = documents.index(2, db)[0]
            self.assertEqual(len(row["vector"]), 384)
            p.write_text("Deliver within 5 days.")
            documents.replace("policy", p, 2, db)
            self.assertNotEqual(documents.index(2, db)[0]["version"], row["version"])
            self.assertEqual(documents.remove("policy", db), 1)
            self.assertEqual(documents.index(2, db), [])
            p.write_text("  ")
            with self.assertRaises(ValueError):
                documents.replace("policy", p, 2, db)

    def test_ask(self):
        with TestClient(app.app) as c:
            ask = lambda q: c.post("/api/ask", json={"question": q}).json()
            self.assertEqual(
                ask("How did the Isolation Forest detect anomalies?")["hits"][0][
                    "source"
                ],
                "K21",
            )
            self.assertEqual(
                ask("Forecast demand tomorrow for store 1")["result"]["forecast"], 37
            )
            self.assertEqual(ask("Reorder point for store 1")["route"], "inventory")
            self.assertFalse(ask("Where is store 78?")["supported"])
            self.assertFalse(ask("What is the capital of France?")["supported"])
            self.assertEqual(measure([1, 0, 2], 3)["mrr"], 0.5)
