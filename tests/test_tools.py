import unittest
from app import app, frame
from fastapi.testclient import TestClient


class StoreComparison(unittest.TestCase):
    def test_compare(self):
        with TestClient(app) as c:
            for bad in [[True, 1], [1, 1], [1, 13], []]:
                self.assertEqual(
                    c.post("/api/compare", json={"stores": bad}).status_code, 422
                )
            r = c.post("/api/compare", json={"stores": [2, 7]}).json()["stores"][0]
            a = frame("processed_sales").query("store==2 and day>=150")
            self.assertEqual(r["demand"], int(a.demand.sum()))
            self.assertEqual(r["fulfilled"] + r["shortage"], r["demand"])
            for q in [
                "Compare stores 2 and 7",
                "Growth at store 2",
                "Compare store 2 with store 7",
            ]:
                ans = c.post("/api/ask", json={"question": q}).json()
                self.assertEqual(ans["route"], "compare")
                self.assertEqual(ans["result"]["store_2_demand"], r["demand"])

    def test_replay(self):
        from retail import replay

        raw = frame("processed_sales").query("store==3").copy()
        x = replay(raw)
        raw.loc[raw.day == 179, "demand"] += 20000
        y = replay(raw)
        for method in ["quantile", "weekly"]:
            self.assertEqual(
                [r[method] for r in x["decisions"]], [r[method] for r in y["decisions"]]
            )
        self.assertGreater(
            y["policies"]["weekly"]["cost"], x["policies"]["weekly"]["cost"]
        )
        with TestClient(app) as c:
            self.assertEqual(
                c.post("/api/backtest", json=dict(store=3, days=151)).status_code, 422
            )
            self.assertEqual(
                c.post("/api/backtest", json=dict(store=3, under=0)).status_code, 422
            )
            a = c.post("/api/backtest", json=dict(store=3)).json()
            self.assertEqual(a, x)
            self.assertEqual(
                a["policies"]["recorded"]["shortage"],
                int(
                    frame("processed_sales")
                    .query("day>=150 and store==3")
                    .shortage.sum()
                ),
            )
