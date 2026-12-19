"""Offline tests for Part 2 steps 1-2 (fog.py + refreshFog).

Run from the repo root:   py -3.12 scripts/test_fog.py
No AWS account or network needed: Open-Meteo and DynamoDB are faked.
"""
import os
import sys
import types
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("TABLE_NAME", "MandiPulse")
os.environ.setdefault("BUCKET_NAME", "test-bucket")
os.environ.setdefault("AWS_REGION", "ap-southeast-2")

try:
    import boto3  # noqa: F401
except ImportError:
    boto3_stub = types.ModuleType("boto3")
    boto3_stub.resource = lambda *a, **k: mock.MagicMock()
    boto3_stub.client = lambda *a, **k: mock.MagicMock()
    dyn = types.ModuleType("boto3.dynamodb")
    cond = types.ModuleType("boto3.dynamodb.conditions")
    cond.Key = mock.MagicMock()
    sys.modules.update({"boto3": boto3_stub, "boto3.dynamodb": dyn, "boto3.dynamodb.conditions": cond})

from handlers import refresh_fog  # noqa: E402
from lib import fog  # noqa: E402
from lib.db import IST, day_pk  # noqa: E402


def point(name, vis, temp=(22, 21, 20)):
    return {"name": name, "visibility": list(vis), "temperature": list(temp)}


class Assess(unittest.TestCase):
    def test_clear_weather(self):
        a = fog.assess([point("A", [16000, 18000, 20000]), point("B", [9000, 9500, 9800])])
        self.assertEqual(a["multiplier"], 1.0)
        self.assertFalse(a["active"])
        self.assertIsNone(a["message"])
        self.assertEqual((a["minVisibilityM"], a["worstPoint"]), (9000, "B"))

    def test_dense_fog_uses_worst_point(self):
        a = fog.assess([point("NH44 Vadipatti", [3000, 150, 900]), point("NH38 Melur", [800, 800, 800])])
        self.assertEqual(a["multiplier"], 1.15)
        self.assertTrue(a["active"])
        self.assertIn("Dense fog on NH44 Vadipatti", a["message"])
        self.assertEqual(a["minVisibilityM"], 150)

    def test_moderate_fog_boundaries(self):
        self.assertEqual(fog.multiplier_for(200), 1.07)
        self.assertEqual(fog.multiplier_for(1000), 1.07)
        self.assertEqual(fog.multiplier_for(1001), 1.0)
        self.assertEqual(fog.multiplier_for(199), 1.15)
        self.assertIn("Moderate fog", fog.assess([point("X", [600])])["message"])

    def test_cold_wave_hint(self):
        self.assertIsNone(fog.assess([point("A", [5000], temp=[10.0])])["coldMessage"])
        cold = fog.assess([point("A", [5000], temp=[12, 9.4])])
        self.assertIn("Cold wave", cold["coldMessage"])
        self.assertEqual(cold["minTempC"], 9.4)
        self.assertFalse(cold["active"])  # cold alone doesn't change prices

    def test_simulation_is_labelled(self):
        a = fog.assess([point("NH44", [15000])], simulate_vis=150, simulate_temp=8)
        self.assertTrue(a["simulated"])
        self.assertTrue(a["message"].startswith("Simulated fog for demo"))
        self.assertTrue(a["coldMessage"].startswith("Simulated for demo"))
        self.assertEqual(a["multiplier"], 1.15)

    def test_failed_points_are_ignored(self):
        a = fog.assess([{"name": "A", "visibility": [], "temperature": []}, point("B", [700])])
        self.assertEqual((a["worstPoint"], a["multiplier"]), ("B", 1.07))
        self.assertEqual(fog.assess([])["multiplier"], 1.0)


class FakeTable:
    def __init__(self):
        self.rows = {}

    def put_item(self, Item):
        for v in Item.values():
            assert not isinstance(v, float), "floats must be Decimal for DynamoDB"
        self.rows[(Item["PK"], Item["SK"])] = dict(Item)

    def get_item(self, Key, **kwargs):
        row = self.rows.get((Key["PK"], Key["SK"]))
        return {"Item": row} if row else {}


META = {"PK": "MARKET#demo", "SK": "META", "name": "Demo",
        "feederPoints": [{"name": "NH44", "lat": Decimal("10.08"), "lon": Decimal("77.96")},
                         {"name": "NH38", "lat": Decimal("10.03"), "lon": Decimal("78.33")}]}


class RefreshFog(unittest.TestCase):
    def setUp(self):
        self.t = FakeTable()
        self.t.put_item(dict(META))
        self.recomputed = []
        self.weather = {"NH44": [12000], "NH38": [15000]}
        patches = [
            mock.patch.object(refresh_fog, "table", lambda: self.t),
            mock.patch.object(refresh_fog, "band_items", lambda m: ["tomato", "onion"]),
            mock.patch.object(refresh_fog, "recompute_band", lambda m, i: self.recomputed.append(i) or {"item": i}),
            mock.patch.object(fog, "fetch_point", self.fake_fetch),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def fake_fetch(self, lat, lon, timeout=8):
        name = "NH44" if lat > 10.05 else "NH38"
        return {"visibility": self.weather[name], "temperature": [21]}

    def alert(self):
        return self.t.rows.get((day_pk("demo"), "ALERT#FOG"))

    def test_clear_day_writes_inactive_alert_without_recompute(self):
        refresh_fog.handler({}, None)
        self.assertFalse(self.alert()["active"])
        self.assertEqual(self.recomputed, [])

    def test_real_fog_recomputes_bands(self):
        self.weather["NH44"] = [180]
        out = refresh_fog.handler({}, None)["results"][0]
        self.assertTrue(self.alert()["active"])
        self.assertEqual(self.alert()["multiplier"], Decimal("1.15"))
        self.assertEqual(out["recomputed"], ["tomato", "onion"])

    def test_simulation_survives_schedule_then_clears(self):
        refresh_fog.handler({"marketId": "demo", "simulateFog": 150, "minutes": 60}, None)
        self.assertTrue(self.alert()["simulated"])
        self.assertIn("simulatedUntil", self.alert())
        self.recomputed.clear()

        out = refresh_fog.handler({}, None)["results"][0]           # 15-min schedule
        self.assertIn("simulation active", out["skipped"])
        self.assertTrue(self.alert()["active"])

        refresh_fog.handler({"marketId": "demo", "clear": True}, None)
        self.assertFalse(self.alert()["active"])
        self.assertFalse(self.alert()["simulated"])
        self.assertEqual(self.recomputed, ["tomato", "onion"])      # band shrinks back

    def test_expired_simulation_is_replaced(self):
        refresh_fog.handler({"marketId": "demo", "simulateFog": 150}, None)
        self.alert()["simulatedUntil"] = (datetime.now(IST) - timedelta(minutes=1)).isoformat(timespec="seconds")
        refresh_fog.handler({}, None)
        self.assertFalse(self.alert()["simulated"])

    def test_open_meteo_down_keeps_old_alert(self):
        self.weather = {"NH44": [], "NH38": []}
        out = refresh_fog.handler({}, None)["results"][0]
        self.assertIn("no weather data", out["skipped"])
        self.assertIsNone(self.alert())

    def test_market_without_meta_is_skipped(self):
        out = refresh_fog.handler({"marketId": "nowhere"}, None)["results"][0]
        self.assertEqual(out["skipped"], "no META row")


if __name__ == "__main__":
    unittest.main(verbosity=2)
