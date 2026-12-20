"""Offline tests for Part 3 step 1 (evening clearance + SNS email).

Run from the repo root:   py -3.12 scripts/test_clearance.py
No AWS account needed: DynamoDB, SNS and the daily quota are faked, so no emails are sent.
"""
import json
import os
import sys
import types
import unittest
from decimal import Decimal
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("TABLE_NAME", "MandiPulse")
os.environ.setdefault("BUCKET_NAME", "test-bucket")
os.environ.setdefault("AWS_REGION", "ap-southeast-2")
os.environ["TOPIC_ARN"] = "arn:aws:sns:ap-southeast-2:123456789012:ClearanceTopic"
os.environ["BOARD_URL"] = "https://example.amplifyapp.com/board.html"

try:
    import boto3  # noqa: F401
    from botocore.exceptions import ClientError
except ImportError:
    class ClientError(Exception):
        def __init__(self, error_response, operation_name):
            super().__init__(str(error_response))
            self.response = error_response

    boto3_stub = types.ModuleType("boto3")
    boto3_stub.resource = lambda *a, **k: mock.MagicMock()
    boto3_stub.client = lambda *a, **k: mock.MagicMock()
    dyn = types.ModuleType("boto3.dynamodb")
    cond = types.ModuleType("boto3.dynamodb.conditions")
    cond.Key = mock.MagicMock()
    botocore = types.ModuleType("botocore")
    exc_mod = types.ModuleType("botocore.exceptions")
    exc_mod.ClientError = ClientError
    exc_mod.BotoCoreError = type("BotoCoreError", (Exception,), {})
    sys.modules.update({"boto3": boto3_stub, "boto3.dynamodb": dyn, "boto3.dynamodb.conditions": cond,
                        "botocore": botocore, "botocore.exceptions": exc_mod})

from handlers import clearance, get_board, start_clearance, subscribe  # noqa: E402
from lib import db, notify, quota  # noqa: E402
from lib.db import day_pk  # noqa: E402


class FakeTable:
    def __init__(self):
        self.rows = {}

    def put_item(self, Item):
        for v in Item.values():
            assert not isinstance(v, float), "floats must be Decimal for DynamoDB"
        self.rows[(Item["PK"], Item["SK"])] = dict(Item)

    def get_item(self, Key, **kwargs):
        row = self.rows.get((Key["PK"], Key["SK"]))
        return {"Item": dict(row)} if row else {}

    def delete_item(self, Key):
        self.rows.pop((Key["PK"], Key["SK"]), None)

    def query(self, **kwargs):
        # Tests use one market on one day; start_clearance only asks for CLEAR# rows.
        return {"Items": [dict(r) for r in self.rows.values()]}


class FakeSns:
    def __init__(self):
        self.published = []
        self.subscribed = []
        self.fail_with = None

    def publish(self, **kw):
        if self.fail_with:
            raise ClientError({"Error": {"Code": self.fail_with, "Message": "x"}}, "Publish")
        self.published.append(kw)
        return {"MessageId": "m1"}

    def subscribe(self, **kw):
        if self.fail_with:
            raise ClientError({"Error": {"Code": self.fail_with, "Message": "x"}}, "Subscribe")
        self.subscribed.append(kw)
        return {"SubscriptionArn": "pending confirmation"}


def ev(body):
    return {"body": json.dumps(body)}


def out(res):
    return res["statusCode"], json.loads(res["body"])


META = {"PK": "MARKET#demo", "SK": "META", "name": "Thiruparankundram Sunday Sandhai"}


class Base(unittest.TestCase):
    def setUp(self):
        self.t = FakeTable()
        self.t.put_item(dict(META))
        self.sns = FakeSns()
        self.quota_ok = True
        self.quota_kinds = []

        def take(kind):
            self.quota_kinds.append(kind)
            return self.quota_ok

        for p in [
            mock.patch.object(clearance, "table", lambda: self.t),
            mock.patch.object(start_clearance, "table", lambda: self.t),
            mock.patch.object(subscribe, "table", lambda: self.t),
            mock.patch.object(get_board, "table", lambda: self.t),
            mock.patch.object(notify, "sns", lambda: self.sns),
            mock.patch.object(quota, "take", take),
        ]:
            p.start()
            self.addCleanup(p.stop)

    def mode(self):
        return (self.t.rows.get((day_pk("demo"), "MODE")) or {}).get("mode")

    def open_clearance(self):
        self.t.put_item({"PK": day_pk("demo"), "SK": "MODE", "mode": "CLEARANCE"})


CRATE = {"marketId": "demo", "stallId": "selvi", "item": "Tomato", "qty": 10, "unit": "kg",
         "price": 21, "discountPct": 30}


class Clearance(Base):
    def test_refused_when_mode_is_normal(self):
        code, body = out(clearance.handler(ev(CRATE), None))
        self.assertEqual(code, 409)
        self.assertEqual(body["mode"], "NORMAL")
        self.assertEqual(self.sns.published, [])
        self.assertEqual(self.quota_kinds, [])          # refused before counting

    def test_posts_crate_and_publishes_with_market_attribute(self):
        self.open_clearance()
        code, body = out(clearance.handler(ev(CRATE), None))
        self.assertEqual(code, 200)
        self.assertTrue(body["notified"])
        row = self.t.rows[(day_pk("demo"), "CLEAR#selvi#tomato")]
        self.assertEqual((row["item"], row["price"], row["discountPct"], row["qty"]), ("tomato", Decimal("21"), 30, Decimal("10")))
        msg = self.sns.published[0]
        self.assertEqual(msg["MessageAttributes"]["marketId"], {"DataType": "String", "StringValue": "demo"})
        self.assertIn("tomato: 10 kg at ₹21/kg (30% off), stall selvi", msg["Message"])
        self.assertIn("board.html?market=demo", msg["Message"])
        self.assertTrue(msg["Subject"].isascii())
        self.assertLess(len(msg["Subject"]), 100)
        self.assertEqual(self.quota_kinds, ["clearance"])

    def test_new_post_overwrites_same_stall_item(self):
        self.open_clearance()
        clearance.handler(ev(CRATE), None)
        clearance.handler(ev({**CRATE, "price": 18, "discountPct": 40}), None)
        crates = [k for k in self.t.rows if k[1].startswith("CLEAR#")]
        self.assertEqual(len(crates), 1)
        self.assertEqual(self.t.rows[crates[0]]["price"], Decimal("18"))

    def test_expired_item_is_refused(self):
        self.open_clearance()
        self.t.put_item({"PK": day_pk("demo"), "SK": "BADGE#selvi#milk", "expired": True, "label": "Expired"})
        code, body = out(clearance.handler(ev({**CRATE, "item": "milk", "unit": "packet"}), None))
        self.assertEqual(code, 400)
        self.assertTrue(body["expired"])
        self.assertFalse(any(k[1].startswith("CLEAR#") for k in self.t.rows))
        self.assertEqual(self.sns.published, [])

    def test_badge_label_is_copied(self):
        self.open_clearance()
        self.t.put_item({"PK": day_pk("demo"), "SK": "BADGE#selvi#tomato", "grade": "A", "label": "Fresh, firm"})
        clearance.handler(ev(CRATE), None)
        self.assertEqual(self.t.rows[(day_pk("demo"), "CLEAR#selvi#tomato")]["badge"], "Fresh, firm")

    def test_validation(self):
        self.open_clearance()
        bad = [
            {**CRATE, "discountPct": 0}, {**CRATE, "discountPct": 95}, {**CRATE, "discountPct": 12.5},
            {**CRATE, "discountPct": None}, {**CRATE, "price": 0}, {**CRATE, "price": "abc"},
            {**CRATE, "unit": "sack"}, {**CRATE, "qty": -2}, {**CRATE, "item": "to#mato"},
            {**CRATE, "stallId": ""},
        ]
        for b in bad:
            self.assertEqual(clearance.handler(ev(b), None)["statusCode"], 400, b)
        self.assertEqual(clearance.handler({"body": "not json"}, None)["statusCode"], 400)
        self.assertEqual(self.sns.published, [])

    def test_qty_is_optional(self):
        self.open_clearance()
        code, body = out(clearance.handler(ev({**CRATE, "qty": None}), None))
        self.assertEqual(code, 200)
        self.assertNotIn("qty", body["crate"])
        self.assertIn("tomato: ₹21/kg", self.sns.published[0]["Message"])

    def test_quota_429(self):
        self.open_clearance()
        self.quota_ok = False
        self.assertEqual(clearance.handler(ev(CRATE), None)["statusCode"], 429)
        self.assertFalse(any(k[1].startswith("CLEAR#") for k in self.t.rows))

    def test_sns_failure_still_lists_crate(self):
        self.open_clearance()
        self.sns.fail_with = "AuthorizationError"
        code, body = out(clearance.handler(ev(CRATE), None))
        self.assertEqual(code, 200)
        self.assertFalse(body["notified"])
        self.assertIn((day_pk("demo"), "CLEAR#selvi#tomato"), self.t.rows)

    def test_board_shows_mode_and_crate(self):
        self.open_clearance()
        clearance.handler(ev(CRATE), None)
        _, board = out(get_board.handler({"pathParameters": {"marketId": "demo"}}, None))
        self.assertEqual(board["mode"], "CLEARANCE")
        self.assertEqual(board["clearance"][0]["item"], "tomato")


class StartClearance(Base):
    def test_schedule_opens_clearance_and_emails_once(self):
        r = start_clearance.handler({}, None)["results"][0]
        self.assertEqual((r["mode"], r["notified"]), ("CLEARANCE", True))
        self.assertEqual(self.mode(), "CLEARANCE")
        self.assertIn("startedAt", self.t.rows[(day_pk("demo"), "MODE")])
        msg = self.sns.published[0]
        self.assertEqual(msg["MessageAttributes"]["marketId"]["StringValue"], "demo")
        self.assertIn("Evening clearance is open at Thiruparankundram", msg["Message"])

        again = start_clearance.handler({}, None)["results"][0]       # second run the same day
        self.assertFalse(again["notified"])
        self.assertEqual(len(self.sns.published), 1)

    def test_no_email_option(self):
        r = start_clearance.handler({"marketId": "demo", "notify": False}, None)["results"][0]
        self.assertEqual((self.mode(), r["notified"]), ("CLEARANCE", False))
        self.assertEqual(self.sns.published, [])

    def test_off_switches_back_and_removes_crates(self):
        start_clearance.handler({"marketId": "demo", "notify": False}, None)
        clearance.handler(ev(CRATE), None)
        r = start_clearance.handler({"marketId": "demo", "mode": "NORMAL"}, None)["results"][0]
        self.assertEqual((self.mode(), r["cratesRemoved"]), ("NORMAL", 1))
        self.assertFalse(any(k[1].startswith("CLEAR#") for k in self.t.rows))
        self.assertEqual(clearance.handler(ev(CRATE), None)["statusCode"], 409)

    def test_market_without_meta_is_skipped(self):
        r = start_clearance.handler({"marketId": "nowhere"}, None)["results"][0]
        self.assertEqual(r["skipped"], "no META row")


class Subscribe(Base):
    def test_subscribes_with_filter_policy_and_saves_row(self):
        code, body = out(subscribe.handler(ev({"marketId": "demo", "email": " Arjun@Example.com "}), None))
        self.assertEqual((code, body), (200, {"ok": True}))
        call = self.sns.subscribed[0]
        self.assertEqual((call["Protocol"], call["Endpoint"]), ("email", "arjun@example.com"))
        self.assertEqual(json.loads(call["Attributes"]["FilterPolicy"]), {"marketId": ["demo"]})
        self.assertTrue(call["ReturnSubscriptionArn"])
        self.assertIn(("MARKET#demo", "SUB#arjun@example.com"), self.t.rows)
        self.assertEqual(self.quota_kinds, ["subscribe"])

    def test_email_is_never_returned(self):
        res = subscribe.handler(ev({"marketId": "demo", "email": "arjun@example.com"}), None)
        self.assertNotIn("arjun", res["body"])

    def test_bad_email(self):
        for e in ["", "arjun", "arjun@", "a@b", "a b@c.com", "x@y.com\nBcc: z@w.com", "a#b@c.com", None]:
            self.assertEqual(subscribe.handler(ev({"marketId": "demo", "email": e}), None)["statusCode"], 400, e)
        self.assertEqual(self.sns.subscribed, [])
        self.assertEqual(self.quota_kinds, [])

    def test_unknown_market(self):
        self.assertEqual(subscribe.handler(ev({"marketId": "nowhere", "email": "a@b.com"}), None)["statusCode"], 404)

    def test_quota_429(self):
        self.quota_ok = False
        self.assertEqual(subscribe.handler(ev({"marketId": "demo", "email": "a@b.com"}), None)["statusCode"], 429)
        self.assertEqual(self.sns.subscribed, [])

    def test_sns_error(self):
        self.sns.fail_with = "InvalidParameter"
        self.assertEqual(subscribe.handler(ev({"marketId": "demo", "email": "a@b.com"}), None)["statusCode"], 400)
        self.sns.fail_with = "Throttled"
        self.assertEqual(subscribe.handler(ev({"marketId": "demo", "email": "a@b.com"}), None)["statusCode"], 502)
        self.assertNotIn(("MARKET#demo", "SUB#a@b.com"), self.t.rows)


class QuotaCaps(unittest.TestCase):
    def test_new_caps_and_env_override(self):
        self.assertEqual(quota.limit_for("clearance"), 50)
        self.assertEqual(quota.limit_for("subscribe"), 20)
        with mock.patch.dict(os.environ, {"SUBSCRIBE_DAILY_LIMIT": "5"}):
            self.assertEqual(quota.limit_for("subscribe"), 5)


class Notify(unittest.TestCase):
    def test_ascii_subject(self):
        s = notify.ascii_subject("⚡ Flash clear: தக்காளி\n30% off " + "x" * 200)
        self.assertTrue(s.isascii())
        self.assertNotIn("\n", s)
        self.assertLess(len(s), 100)


if __name__ == "__main__":
    unittest.main(verbosity=2)
