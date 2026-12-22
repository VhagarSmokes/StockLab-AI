import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import app as service


class ServiceTests(unittest.TestCase):
    def test_unready(self):
        with (
            tempfile.TemporaryDirectory() as temp,
            patch.object(service, "ROOT", Path(temp)),
        ):
            with TestClient(service.app, raise_server_exceptions=False) as c:
                self.assertEqual(c.get("/api/health").status_code, 503)
                self.assertEqual(c.get("/api/live").status_code, 200)
                self.assertEqual(c.get("/api/dashboard").status_code, 503)
                self.assertEqual(
                    c.post("/api/forecast", json={"store": 1}).status_code, 503
                )

    def test_contracts(self):
        with TestClient(service.app) as c:
            for body in [
                {"store": True},
                {"store": "1"},
                {"store": 1, "product": "bread"},
                {"store": 1, "promotion": "yes"},
                {"store": 1, "stock": -1},
            ]:
                self.assertEqual(
                    c.post("/api/forecast", json=body).status_code, 422, body
                )
            self.assertEqual(c.get("/api/health").json()["status"], "ready")
            self.assertEqual(
                c.post("/api/forecast", json=dict(store=1)).json()["forecast"], 37
            )
            self.assertEqual(
                c.post(
                    "/api/forecast", json=dict(store=12, promotion=True, stock=90)
                ).json()["risk"],
                0.9829,
            )
            self.assertEqual(
                c.get("/api/dashboard").json()["summary"]["store_days"], 2160
            )
            self.assertEqual(
                c.post("/api/sentiment", json={"review": "zzzzzzzz"}).status_code, 422
            )
