import unittest
import os, tempfile, zipfile, io
from pathlib import Path
from unittest.mock import patch
import ledger, documents, grounded, app
from fastapi.testclient import TestClient


class ReleaseTests(unittest.TestCase):
    def test_accounting(self):
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(ledger, "DB", Path(folder) / "ledger.sqlite3"),
            TestClient(app.app) as c,
        ):
            csv = Path("assets/movements.csv").read_bytes()

            def post(data, commit=True):
                return c.post(
                    "/api/movements",
                    params={"commit": commit},
                    content=data,
                    headers={"content-type": "text/csv"},
                )

            self.assertEqual(post(csv, False).json()["added"], 6)
            self.assertEqual(c.get("/api/movements").json()["rows"], 0)
            rows = post(csv).json()["products"]
            milk = next(r for r in rows if r["sku"] == "Milk")
            self.assertEqual(milk["closing"], 3)
            self.assertAlmostEqual(milk["turnover"], 55 / 10.75, places=4)
            self.assertEqual(post(csv).json()["duplicates"], 6)
            self.assertEqual(post(csv.replace(b"Milk,8", b"Milk,9")).status_code, 422)
            self.assertEqual(
                post(
                    csv.splitlines()[0]
                    + b"\nT99,2025-01-04,Delhi-1,Milk,3,0,0,0,0,22,28,12"
                ).status_code,
                422,
            )
            self.assertEqual(c.get("/api/movements").json()["rows"], 6)
            r = c.post(
                "/api/ask", json={"mode": "ledger", "question": "Show low stock"}
            ).json()
            self.assertEqual(r["result"]["low"], 1)
            self.assertIn("Milk", r["answer"])

    def test_scoped_route(self):
        with (
            TestClient(app.app) as c,
            patch.dict(os.environ, GENESIS_OLLAMA_MODEL="local"),
            patch("grounded.call_local", return_value=([1], {})) as model,
        ):
            r = c.post(
                "/api/ask", json={"question": "What should I bring in for store 3?"}
            ).json()
            self.assertEqual(r["route"], "inventory")
            self.assertIn("local tool selector", r["trace"])
            self.assertIn("reorder_point", r["result"])
            self.assertEqual(
                c.post("/api/ask", json={"question": "Demand for store 80"}).json()[
                    "route"
                ],
                "clarify",
            )
            self.assertEqual(model.call_count, 1)
            model.return_value = ([8], {})
            self.assertIsNone(grounded.select_tool("test"))

    def test_word_and_fallback(self):
        with tempfile.TemporaryDirectory() as folder:
            doc = Path(folder) / "ops.docx"
            with zipfile.ZipFile(doc, "w") as z:
                z.writestr(
                    "word/document.xml",
                    '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>Deliver by 4 pm.</w:t></w:r></w:p></w:document>',
                )
            self.assertEqual(documents.pages(doc)[1], [(1, "Deliver by 4 pm.")])
        example = [dict(source="S1", page=1, text="Deliver by 4 pm.")]
        with (
            patch.dict(os.environ, GENESIS_OLLAMA_MODEL="local"),
            patch("grounded.call_local", side_effect=OSError) as llm,
        ):
            a = grounded.compose("When to deliver?", example)
            self.assertEqual(llm.call_count, 2)
            self.assertEqual(a["citations"][0]["quote"], example[0]["text"])

    def test_access(self):
        with (
            TestClient(app.app) as c,
            patch.dict(os.environ, STOCKLAB_API_KEY="fixture"),
        ):
            self.assertEqual(c.get("/api/dashboard").status_code, 401)
            self.assertEqual(
                c.get("/api/dashboard", headers={"X-API-Key": "fixture"}).status_code,
                200,
            )

    def test_doc_api(self):
        with tempfile.TemporaryDirectory() as folder, TestClient(app.app) as c:
            # Isolate the default operator database from a developer's own index.
            from functools import partial

            db = Path(folder) / "test.sqlite3"
            with (
                patch.object(documents, "DEFAULT", db),
                patch.object(documents, "replace", partial(documents.replace, db=db)),
            ):

                def add():
                    return c.post(
                        "/api/documents?ext=txt&name=guide",
                        content=b"Route returns to desk four.",
                        headers={"content-type": "application/octet-stream"},
                    )

                self.assertEqual(add().status_code, 200)
                self.assertEqual(add().status_code, 409)
                row = c.get("/api/documents").json()[0]
                self.assertEqual(
                    c.post(
                        "/api/documents/remove",
                        params={"name": "guide", "version": "0" * 64},
                    ).status_code,
                    409,
                )
                self.assertEqual(
                    c.post(
                        "/api/documents/remove",
                        params={"name": "guide", "version": row["version"]},
                    ).json()["chunks_removed"],
                    1,
                )
                self.assertEqual(
                    [x["event"] for x in c.get("/api/documents/history").json()],
                    ["remove", "index"],
                )
