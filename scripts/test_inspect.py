"""Offline tests for Part 2 steps 3-4 (POST /inspect: freshness + expiry badges).

Run from the repo root:   py -3.12 scripts/test_inspect.py
No AWS account needed: S3, Bedrock and DynamoDB are faked, so no credits are spent.
"""
import io
import json
import os
import sys
import types
import unittest
from datetime import date
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("TABLE_NAME", "MandiPulse")
os.environ.setdefault("BUCKET_NAME", "test-bucket")
os.environ.setdefault("AWS_REGION", "ap-southeast-2")
os.environ.setdefault("VISION_MODEL_ID", "amazon.nova-lite-v1:0")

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
    config_mod = types.ModuleType("botocore.config")
    config_mod.Config = lambda **k: None
    exc_mod = types.ModuleType("botocore.exceptions")
    exc_mod.ClientError = ClientError
    exc_mod.BotoCoreError = type("BotoCoreError", (Exception,), {})
    sys.modules.update({"boto3": boto3_stub, "boto3.dynamodb": dyn, "boto3.dynamodb.conditions": cond,
                        "botocore": botocore, "botocore.config": config_mod, "botocore.exceptions": exc_mod})

from handlers import get_board, inspect_photo  # noqa: E402
from lib import db  # noqa: E402

TODAY = date(2026, 12, 19)


class FakeTable:
    def __init__(self):
        self.rows = {}

    def put_item(self, Item):
        self.rows[(Item["PK"], Item["SK"])] = dict(Item)

    def get_item(self, Key):
        row = self.rows.get((Key["PK"], Key["SK"]))
        return {"Item": row} if row else {}

    def query(self, **kwargs):
        return {"Items": list(self.rows.values())}


class FakeS3:
    def __init__(self, objects):
        self.objects = objects

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            raise ClientError({"Error": {"Code": "NoSuchKey", "Message": "nope"}}, "GetObject")
        data = self.objects[Key]
        return {"Body": io.BytesIO(data), "ContentLength": len(data)}

    def put_object(self, Bucket, Key, Body, **kwargs):
        self.objects[Key] = Body


class ExpiryLogic(unittest.TestCase):
    def badge(self, **raw):
        return inspect_photo.packaged_badge(raw, TODAY)

    def test_near_expiry_within_2_days(self):
        b = self.badge(mfgDate="2026-12-15", expDate="2026-12-21")
        self.assertTrue(b["nearExpiry"])
        self.assertFalse(b["expired"])
        self.assertEqual(b["label"], "Expires in 2 days")

    def test_expires_today_is_near_not_expired(self):
        b = self.badge(expDate="2026-12-19")
        self.assertEqual((b["nearExpiry"], b["expired"], b["label"]), (True, False, "Expires today"))

    def test_expired_yesterday(self):
        b = self.badge(expDate="2026-12-18")
        self.assertEqual((b["nearExpiry"], b["expired"]), (False, True))
        self.assertIn("do not sell", b["label"])

    def test_far_from_expiry(self):
        b = self.badge(expDate="2027-03-01")
        self.assertEqual((b["nearExpiry"], b["expired"]), (False, False))

    def test_best_before_months_from_mfg(self):
        b = self.badge(mfgDate="2026-06-30", expDate=None, bestBeforeMonths=6)
        self.assertEqual(b["expDate"], "2026-12-30")       # month-end safe
        b = self.badge(mfgDate="2026-08-31", bestBeforeMonths="4")
        self.assertEqual(b["expDate"], "2026-12-31")
        self.assertFalse(b["nearExpiry"])

    def test_low_confidence_date_is_not_published(self):
        b = self.badge(expDate="2026-12-18", confidence=0.4)       # would be "Expired: do not sell"
        self.assertIsNone(b["expDate"])
        self.assertEqual((b["nearExpiry"], b["expired"]), (False, False))
        self.assertEqual(b["unsureExpDate"], "2026-12-18")
        self.assertIn("unclear", b["label"])
        sure = self.badge(expDate="2026-12-18", confidence=0.6)
        self.assertTrue(sure["expired"])

    def test_unreadable_date_is_not_guessed(self):
        b = self.badge(mfgDate="null", expDate="31/12/26")
        self.assertIsNone(b["expDate"])
        self.assertEqual((b["nearExpiry"], b["expired"]), (False, False))
        self.assertEqual(b["label"], "Expiry date not readable")


class ProduceLogic(unittest.TestCase):
    def test_normalizes_grade_and_clamps(self):
        b = inspect_photo.produce_badge({"grade": "b", "label": "Firm, slight spots",
                                         "bestWithinHrs": 500, "reasons": ["a", "b", "c", "d"], "confidence": 1.7})
        self.assertEqual((b["grade"], b["bestWithinHrs"], len(b["reasons"])), ("B", 168, 3))
        self.assertEqual(float(b["confidence"]), 1.0)

    def test_bad_grade_becomes_none_with_fallback_label(self):
        b = inspect_photo.produce_badge({"grade": "excellent"})
        self.assertIsNone(b["grade"])
        self.assertEqual(b["label"], "Checked")


class Mismatch(unittest.TestCase):
    def test_matches(self):
        for typed, seen in [("tomato", "tomato"), ("tomato", "cherry tomatoes"), ("brinjal", "eggplant"),
                            ("coriander", "cilantro"), ("tomato", "vegetables"), ("tomato", None),
                            ("onion", "red onions"), ("தக்காளி", "tomato"), ("spinach", "greens")]:
            self.assertFalse(inspect_photo.item_mismatch(typed, seen), (typed, seen))

    def test_mismatches(self):
        for typed, seen in [("tomato", "onion"), ("potato", "carrot"), ("spinach", "coriander")]:
            self.assertTrue(inspect_photo.item_mismatch(typed, seen), (typed, seen))


class InspectEndpoint(unittest.TestCase):
    def setUp(self):
        self.t = FakeTable()
        self.s3 = FakeS3({"images/abc123.jpg": b"\xff\xd8fakejpeg", "images/big.jpg": b"x" * 3_800_000})
        self.vision = mock.MagicMock()
        self.patches = [
            mock.patch.object(inspect_photo, "table", lambda: self.t),
            mock.patch.object(get_board, "table", lambda: self.t),
            mock.patch.object(inspect_photo, "s3", lambda: self.s3),
            mock.patch.object(inspect_photo, "invoke_image_json", self.vision),
            mock.patch.object(inspect_photo, "today_ist", lambda: "2026-12-19"),
            mock.patch.object(db, "today_ist", lambda: "2026-12-19"),
            mock.patch.object(inspect_photo.quota, "take", lambda kind: self.quota_ok),
        ]
        self.quota_ok = True
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def post(self, **body):
        res = inspect_photo.handler({"body": json.dumps(body)}, None)
        return res["statusCode"], json.loads(res["body"])

    def test_produce_badge_row(self):
        self.vision.return_value = {"item": "tomato", "grade": "A", "label": "Fresh, firm",
                                    "bestWithinHrs": 48, "reasons": ["glossy skin"], "confidence": 0.8}
        status, out = self.post(marketId="demo", stallId="selvi", item="Tomato",
                                imageKey="images/abc123.jpg", mode="produce")
        self.assertEqual(status, 200)
        self.assertEqual(out["badge"]["grade"], "A")
        row = self.t.get_item({"PK": "MKT#demo#2026-12-19", "SK": "BADGE#selvi#tomato"})["Item"]
        for k in ("item", "mode", "grade", "label", "bestWithinHrs", "imageKey", "checkedAt"):
            self.assertIn(k, row)
        # image sent as jpeg bytes with the freshness prompt
        args = self.vision.call_args[0]
        self.assertEqual((args[2], args[3]), (b"\xff\xd8fakejpeg", "jpeg"))
        self.assertIn("grade loose produce", args[1])

    def test_local_language_item_falls_back_to_model_english_name(self):
        self.vision.return_value = {"item": "brinjal", "grade": "B", "label": "Some soft spots"}
        status, out = self.post(marketId="demo", stallId="selvi", item="వంకాయలు",   # Telugu plural, not in the page's list
                                imageKey="images/abc123.jpg", mode="produce")
        self.assertEqual(status, 200)
        self.assertEqual(out["badge"]["item"], "brinjal")
        self.assertIn(("MKT#demo#2026-12-19", "BADGE#selvi#brinjal"), self.t.rows)

    def test_packaged_uses_model_product_when_no_item(self):
        self.vision.return_value = {"product": "Milk", "mfgDate": "2026-12-17", "expDate": "2026-12-20",
                                    "rawText": "PKD 17/12/26 USE BY 20/12/26", "confidence": 0.9}
        status, out = self.post(marketId="demo", stallId="selvi", imageKey="images/abc123.jpg", mode="packaged")
        self.assertEqual(status, 200)
        b = out["badge"]
        self.assertEqual((b["item"], b["nearExpiry"], b["expired"]), ("milk", True, False))
        self.assertIn(("MKT#demo#2026-12-19", "BADGE#selvi#milk"), self.t.rows)
        self.assertIn("Today is 2026-12-19", self.vision.call_args[0][1])

    def test_board_returns_badge(self):
        self.vision.return_value = {"product": "bread", "expDate": "2026-12-18"}
        self.post(marketId="demo", stallId="s9", imageKey="images/abc123.jpg", mode="packaged")
        res = get_board.handler({"pathParameters": {"marketId": "demo"}}, None)
        badges = json.loads(res["body"])["badges"]
        self.assertEqual(len(badges), 1)
        self.assertTrue(badges[0]["expired"])
        self.assertNotIn("PK", badges[0])

    def test_vision_failure_is_502_and_writes_nothing(self):
        self.vision.side_effect = ClientError({"Error": {"Code": "AccessDeniedException", "Message": "x"}}, "Converse")
        status, _ = self.post(marketId="demo", stallId="selvi", item="tomato", imageKey="images/abc123.jpg", mode="produce")
        self.assertEqual(status, 502)
        self.assertEqual(self.t.rows, {})

    def test_mismatch_asks_then_confirm_reuses_cached_reply(self):
        self.vision.return_value = {"item": "onion", "grade": "A", "label": "Firm, dry skins"}
        req = dict(marketId="demo", stallId="selvi", item="tomato", imageKey="images/abc123.jpg", mode="produce")
        status, out = self.post(**req)
        self.assertEqual(status, 409)
        self.assertEqual((out["mismatch"], out["modelItem"]), (True, "onion"))
        self.assertEqual(self.t.rows, {})                       # nothing published yet

        status, out = self.post(**{**req, "confirmMismatch": True})   # vendor: "Keep tomato"
        self.assertEqual(status, 200)
        self.assertIn(("MKT#demo#2026-12-19", "BADGE#selvi#tomato"), self.t.rows)
        status, _ = self.post(**{**req, "item": "onion"})           # or "Use onion"
        self.assertEqual(status, 200)
        self.assertEqual(self.vision.call_count, 1)             # one paid call for the whole exchange

    def test_daily_limit_returns_429_without_calling_bedrock(self):
        self.quota_ok = False
        status, _ = self.post(marketId="demo", stallId="selvi", item="tomato",
                              imageKey="images/abc123.jpg", mode="produce")
        self.assertEqual(status, 429)
        self.vision.assert_not_called()

    def test_validation(self):
        good = {"marketId": "demo", "stallId": "selvi", "item": "tomato", "imageKey": "images/abc123.jpg", "mode": "produce"}
        bad = [
            {**good, "mode": "x"},
            {**good, "item": ""},                                  # produce needs an item
            {**good, "imageKey": "audio/abc.webm"},
            {**good, "imageKey": "images/../secret.jpg"},
            {**good, "stallId": "a#b"},
            {**good, "imageKey": "images/missing.jpg"},            # not uploaded
            {**good, "imageKey": "images/big.jpg"},                # over 3.75 MB
        ]
        for body in bad:
            status, _ = self.post(**body)
            self.assertEqual(status, 400, body)
        self.vision.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=1)
