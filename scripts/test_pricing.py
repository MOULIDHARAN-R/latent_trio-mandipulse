"""Offline tests for Part 1 step 4 (pricing.py band + POST /prices).

Run from the repo root:   python scripts/test_pricing.py
No AWS account needed: DynamoDB is replaced with a small in-memory fake.
"""
import json
import os
import sys
import types
import unittest
from datetime import datetime, timedelta
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("TABLE_NAME", "MandiPulse")
os.environ.setdefault("BUCKET_NAME", "test-bucket")
os.environ.setdefault("AWS_REGION", "ap-southeast-2")

# --- stub boto3 if it is not installed (the Lambda runtime has it) ---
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

from handlers import get_board, submit_price  # noqa: E402
from lib import db, pricing  # noqa: E402
from lib.db import IST  # noqa: E402


class FakeTable:
    """Just enough of a DynamoDB Table for these handlers. Rows are kept in a dict by (PK, SK)."""

    def __init__(self):
        self.rows = {}

    def put_item(self, Item):
        self.rows[(Item["PK"], Item["SK"])] = dict(Item)

    def get_item(self, Key, **kwargs):
        row = self.rows.get((Key["PK"], Key["SK"]))
        return {"Item": row} if row else {}

    def query(self, **kwargs):
        # The board test uses one market on one day, so returning every row is enough here.
        return {"Items": list(self.rows.values())}

    def by_prefix(self, pk, sk_prefix=""):
        return [r for (p, s), r in sorted(self.rows.items()) if p == pk and s.startswith(sk_prefix)]


def entry(stall, price, minutes_ago=0, unit="kg"):
    ts = (datetime.now(IST) - timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")
    return {"stallId": stall, "price": price, "ts": ts, "unit": unit}


class SourceCap(unittest.TestCase):
    def test_one_source_counts_at_most_3_stalls(self):
        now = datetime.now(IST)
        honest = [dict(entry(f"real{i}", 30 + i), src=f"ip{i}") for i in range(4)]
        flood = [dict(entry(f"fake{i}", 90), src="attacker") for i in range(20)]
        prices, _ = pricing.pick_prices(honest + flood, now)
        self.assertEqual(len(prices), 4 + 3)
        band = pricing.compute_band(prices)
        self.assertLess(band["median"], 60)      # 20 fake stalls at 90 can't take over the band

    def test_rows_without_src_are_not_capped(self):
        prices, _ = pricing.pick_prices([entry(f"s{i}", 30) for i in range(6)], datetime.now(IST))
        self.assertEqual(len(prices), 6)

    def test_submit_price_stores_hashed_ip_only(self):
        ev = {"requestContext": {"http": {"sourceIp": "203.0.113.7"}}}
        src = submit_price.source_id(ev)
        self.assertEqual(len(src), 12)
        self.assertNotIn("203.0.113.7", src)
        self.assertIsNone(submit_price.source_id({}))


class BandMath(unittest.TestCase):
    def test_percentile_matches_numpy(self):
        self.assertEqual(pricing.percentile([10, 20, 30, 40], 25), 17.5)
        self.assertEqual(pricing.percentile([10, 20, 30, 40], 50), 25)
        self.assertEqual(pricing.percentile([7], 75), 7)

    def test_outlier_is_dropped(self):
        # 99 is the Transcribe mishearing of 9 from the Dec 18 test; it must not drag the band up.
        band = pricing.compute_band([28, 30, 30, 32, 99])
        self.assertEqual(band["n"], 5)
        self.assertLessEqual(band["high"], 32)
        self.assertEqual(band["median"], 30)

    def test_narrow_band_becomes_plus_minus_5pct(self):
        band = pricing.compute_band([40, 40, 40])
        self.assertEqual((band["low"], band["high"], band["median"]), (38, 42, 40))

    def test_single_price(self):
        band = pricing.compute_band([30])
        self.assertEqual((band["low"], band["high"], band["n"]), (29, 32, 1))  # 28.5 -> 29, 31.5 -> 32

    def test_fog_widens_only_upper_bound(self):
        clear = pricing.compute_band([20, 25, 30, 35])
        fog = pricing.compute_band([20, 25, 30, 35], multiplier=1.15)
        self.assertEqual(fog["low"], clear["low"])
        self.assertGreater(fog["high"], clear["high"])

    def test_no_prices(self):
        self.assertIsNone(pricing.compute_band([]))

    def test_rupees_rounds_half_up(self):
        self.assertEqual(pricing.rupees(2.5), 3)
        self.assertEqual(pricing.rupees(28.49), 28)


class PickPrices(unittest.TestCase):
    def test_latest_price_per_stall(self):
        prices, unit = pricing.pick_prices(
            [entry("s1", 30, 50), entry("s1", 40, 5), entry("s2", 32, 10), entry("s3", 31, 1)],
            datetime.now(IST))
        self.assertEqual(sorted(prices), [31, 32, 40])
        self.assertEqual(unit, "kg")

    def test_uses_last_hour_when_3_stalls_reported(self):
        prices, _ = pricing.pick_prices(
            [entry("old", 80, 120), entry("a", 30, 5), entry("b", 31, 5), entry("c", 32, 5)],
            datetime.now(IST))
        self.assertEqual(sorted(prices), [30, 31, 32])

    def test_widens_to_whole_day_when_few_recent(self):
        prices, _ = pricing.pick_prices(
            [entry("old1", 28, 300), entry("old2", 29, 200), entry("a", 30, 5)], datetime.now(IST))
        self.assertEqual(sorted(prices), [28, 29, 30])

    def test_one_unit_per_band(self):
        prices, unit = pricing.pick_prices(
            [entry("a", 10, 1, "bunch"), entry("b", 12, 2, "bunch"), entry("c", 60, 3, "kg")],
            datetime.now(IST))
        self.assertEqual(unit, "bunch")
        self.assertEqual(sorted(prices), [10, 12])


class PricesEndpoint(unittest.TestCase):
    def setUp(self):
        self.t = FakeTable()
        self.patches = [
            mock.patch.object(submit_price, "table", lambda: self.t),
            mock.patch.object(pricing, "table", lambda: self.t),
            mock.patch.object(get_board, "table", lambda: self.t),
            mock.patch.object(pricing, "load_entries",
                              lambda m, item, date=None: self.t.by_prefix(db.day_pk(m, date), f"PRICE#{item}#")),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def post(self, **body):
        res = submit_price.handler({"body": json.dumps(body)}, None)
        return res["statusCode"], json.loads(res["body"])

    def test_saves_price_and_band(self):
        for stall, price in [("s1", 28), ("s2", 30), ("s3", 32)]:
            status, out = self.post(marketId="demo", stallId=stall, item="Tomato", qty=1, unit="kg",
                                    price=price, lang="ta-IN", transcript="தக்காளி கிலோ ₹30")
            self.assertEqual(status, 200)
        band = out["band"]
        self.assertEqual((band["item"], band["unit"], band["n"], band["median"]), ("tomato", "kg", 3, 30))
        self.assertFalse(out["priceWarning"])   # 32 is outside 29-31 but an honest price
        self.assertEqual(len(self.t.by_prefix(db.day_pk("demo"), "PRICE#tomato#")), 3)
        self.assertIsNotNone(self.t.get_item({"PK": db.day_pk("demo"), "SK": "BAND#tomato"}).get("Item"))

    def test_misheard_price_flagged_out_of_band(self):
        for stall, price in [("s1", 9), ("s2", 10), ("s3", 9), ("s4", 10)]:
            self.post(marketId="demo", stallId=stall, item="tomato", unit="kg", price=price)
        _, out = self.post(marketId="demo", stallId="s5", item="tomato", unit="kg", price=99)
        self.assertTrue(out["priceWarning"])
        self.assertLess(out["band"]["high"], 20)

    def test_fog_alert_applies_multiplier(self):
        self.t.put_item({"PK": db.day_pk("demo"), "SK": "ALERT#FOG", "active": True, "multiplier": 1.15})
        _, out = self.post(marketId="demo", stallId="s1", item="tomato", unit="kg", price=40)
        self.assertTrue(out["band"]["fogApplied"])
        self.assertEqual(out["band"]["high"], 48)   # 40 * 1.05 * 1.15 = 48.3

    def test_board_shows_band(self):
        self.post(marketId="demo", stallId="s1", item="spinach", unit="bunch", price=15)
        res = get_board.handler({"pathParameters": {"marketId": "demo"}}, None)
        items = json.loads(res["body"])["items"]
        self.assertEqual(items[0]["item"], "spinach")
        self.assertEqual(items[0]["unit"], "bunch")
        self.assertEqual(items[0]["n"], 1)

    def test_validation(self):
        cases = [
            {"stallId": "s1", "item": "tomato", "price": 30},                       # no marketId
            {"marketId": "demo", "stallId": "s1", "item": "tomato", "price": 0},    # zero price
            {"marketId": "demo", "stallId": "s1", "item": "tomato", "price": "abc"},
            {"marketId": "demo", "stallId": "s1", "item": "tomato", "price": 30, "unit": "sack"},
            {"marketId": "demo", "stallId": "s1", "item": "to#mato", "price": 30},
            {"marketId": "demo", "stallId": "s1", "item": "tomato", "price": 30, "qty": -2},
        ]
        for body in cases:
            status, _ = self.post(**body)
            self.assertEqual(status, 400, body)
        res = submit_price.handler({"body": "not json"}, None)
        self.assertEqual(res["statusCode"], 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
