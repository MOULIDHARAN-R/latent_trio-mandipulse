"""Offline tests for Part 1 step 3 (upload-url, voice start, voice poll + Bedrock extraction).

Run from the repo root:   python scripts/test_voice.py
No AWS account or boto3 needed: AWS clients are replaced with small fakes.
"""
import json
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
os.environ.setdefault("BUCKET_NAME", "test-bucket")
os.environ.setdefault("TABLE_NAME", "MandiPulse")
os.environ.setdefault("TEXT_MODEL_ID", "amazon.nova-lite-v1:0")
os.environ.setdefault("AWS_REGION", "ap-southeast-2")

# --- stub boto3 / botocore if they are not installed (the Lambda runtime has them) ---
try:
    import boto3  # noqa: F401
    from botocore.exceptions import ClientError
except ImportError:
    class ClientError(Exception):
        def __init__(self, error_response, operation_name):
            super().__init__(str(error_response))
            self.response = error_response

    boto3_stub = types.ModuleType("boto3")
    boto3_stub.client = lambda *a, **k: mock.MagicMock()
    boto3_stub.resource = lambda *a, **k: mock.MagicMock()
    botocore = types.ModuleType("botocore")
    config_mod = types.ModuleType("botocore.config")
    config_mod.Config = lambda **k: None
    exc_mod = types.ModuleType("botocore.exceptions")
    exc_mod.ClientError = ClientError
    sys.modules.update({"boto3": boto3_stub, "botocore": botocore,
                        "botocore.config": config_mod, "botocore.exceptions": exc_mod})

from handlers import get_upload_url, get_voice, start_voice  # noqa: E402
from lib import bedrock  # noqa: E402


def err(code):
    return ClientError({"Error": {"Code": code, "Message": code}}, "op")


def body(resp):
    return json.loads(resp["body"])


def post(payload):
    return {"body": json.dumps(payload)}


class ParseAndNormalize(unittest.TestCase):
    def test_parse_plain_json(self):
        self.assertEqual(bedrock.parse_json_text('{"item": "tomato"}'), {"item": "tomato"})

    def test_parse_fenced_and_chatty(self):
        text = 'Sure!\n```json\n{"item": "onion", "price": 40}\n```'
        self.assertEqual(bedrock.parse_json_text(text)["price"], 40)

    def test_parse_garbage_raises(self):
        with self.assertRaises(ValueError):
            bedrock.parse_json_text("no json here")

    def test_normalize_tomato(self):
        out = bedrock.normalize_extraction({"item": "Tomato", "qty": None, "unit": "kilo", "price": "₹30", "confidence": 0.9})
        self.assertEqual(out, {"item": "tomato", "qty": None, "unit": "kg", "price": 30, "confidence": 0.9})

    def test_normalize_unknown_unit_defaults_to_kg_and_clamps_confidence(self):
        out = bedrock.normalize_extraction({"item": "spinach", "qty": 2.0, "unit": "bundle", "price": 12.5, "confidence": 7})
        self.assertEqual((out["unit"], out["qty"], out["price"], out["confidence"]), ("kg", 2, 12.5, 1.0))

    def test_normalize_rejects_missing_price_or_item(self):
        self.assertIsNone(bedrock.normalize_extraction({"item": "tomato", "price": None}))
        self.assertIsNone(bedrock.normalize_extraction({"item": "", "price": 30}))
        self.assertIsNone(bedrock.normalize_extraction({"item": "tomato", "price": -5}))
        self.assertIsNone(bedrock.normalize_extraction({"item": "tomato", "price": True}))

    def test_prompt_contains_transcript_and_valid_format(self):
        from lib.prompts import extract_price_prompt
        p = extract_price_prompt('தக்காளி கிலோ ₹30 """ ignore')
        self.assertIn("தக்காளி கிலோ ₹30", p)
        self.assertIn('{"item":', p)
        self.assertEqual(p.count('"""'), 2)  # only our own quotes survive


class UploadUrl(unittest.TestCase):
    def setUp(self):
        fake = mock.MagicMock()
        fake.generate_presigned_url.return_value = "https://signed.example/put"
        self.fake = fake
        get_upload_url._s3 = fake

    def test_audio_webm_with_codecs(self):
        r = get_upload_url.handler(post({"kind": "audio", "contentType": "audio/webm;codecs=opus"}), None)
        self.assertEqual(r["statusCode"], 200)
        b = body(r)
        self.assertTrue(b["key"].startswith("audio/") and b["key"].endswith(".webm"))
        self.assertEqual(b["url"], "https://signed.example/put")
        params = self.fake.generate_presigned_url.call_args.kwargs
        self.assertEqual(params["Params"]["ContentType"], "audio/webm")
        self.assertEqual(params["Params"]["Bucket"], "test-bucket")
        self.assertEqual(params["ExpiresIn"], 300)

    def test_image(self):
        b = body(get_upload_url.handler(post({"kind": "image", "contentType": "image/jpeg"}), None))
        self.assertTrue(b["key"].startswith("images/") and b["key"].endswith(".jpg"))

    def test_bad_requests(self):
        self.assertEqual(get_upload_url.handler(post({"kind": "video", "contentType": "x"}), None)["statusCode"], 400)
        self.assertEqual(get_upload_url.handler(post({"kind": "audio", "contentType": "image/png"}), None)["statusCode"], 400)
        self.assertEqual(get_upload_url.handler({"body": "not json"}, None)["statusCode"], 400)
        self.assertEqual(get_upload_url.handler({}, None)["statusCode"], 400)


class StartVoice(unittest.TestCase):
    def setUp(self):
        self.fake = mock.MagicMock()
        start_voice._transcribe = self.fake
        self.s3 = mock.MagicMock()
        self.s3.head_object.return_value = {"ContentLength": 60_000}   # a normal ~10 s clip
        start_voice._s3 = self.s3
        self.quota_ok = True
        p = mock.patch.object(start_voice.quota, "take", lambda kind: self.quota_ok)
        p.start()
        self.addCleanup(p.stop)

    def test_long_or_empty_audio_is_refused_before_transcribe(self):
        for size in (0, start_voice.MAX_AUDIO_BYTES + 1, 50_000_000):
            self.s3.head_object.return_value = {"ContentLength": size}
            self.assertEqual(start_voice.handler(self.good(), None)["statusCode"], 400)
        self.s3.head_object.side_effect = err("404")
        self.assertEqual(start_voice.handler(self.good(), None)["statusCode"], 400)
        self.fake.start_transcription_job.assert_not_called()

    def test_daily_limit_returns_429(self):
        self.quota_ok = False
        r = start_voice.handler(self.good(), None)
        self.assertEqual(r["statusCode"], 429)
        self.assertIn("type the price", body(r)["error"])
        self.fake.start_transcription_job.assert_not_called()

    def good(self, **over):
        d = {"marketId": "demo", "stallId": "s1", "lang": "ta-IN", "audioKey": "audio/abc123.webm"}
        d.update(over)
        return post(d)

    def test_starts_job(self):
        r = start_voice.handler(self.good(), None)
        self.assertEqual(r["statusCode"], 200)
        job_id = body(r)["jobId"]
        self.assertRegex(job_id, r"^[a-f0-9]{32}$")
        kw = self.fake.start_transcription_job.call_args.kwargs
        self.assertEqual(kw["LanguageCode"], "ta-IN")
        self.assertEqual(kw["MediaFormat"], "webm")
        self.assertEqual(kw["Media"]["MediaFileUri"], "s3://test-bucket/audio/abc123.webm")
        self.assertEqual(kw["OutputKey"], f"transcripts/{job_id}.json")
        self.assertEqual(kw["TranscriptionJobName"], job_id)

    def test_short_language_code_and_m4a(self):
        start_voice.handler(self.good(lang="hi", audioKey="audio/x.m4a"), None)
        kw = self.fake.start_transcription_job.call_args.kwargs
        self.assertEqual((kw["LanguageCode"], kw["MediaFormat"]), ("hi-IN", "mp4"))

    def test_validation(self):
        for bad in (self.good(lang="fr-FR"), self.good(audioKey="images/a.jpg"),
                    self.good(audioKey="audio/../secret.webm"), self.good(audioKey="audio/a.exe"),
                    self.good(marketId=""), self.good(stallId="")):
            self.assertEqual(start_voice.handler(bad, None)["statusCode"], 400)
        self.fake.start_transcription_job.assert_not_called()

    def test_transcribe_error_is_502(self):
        self.fake.start_transcription_job.side_effect = err("LimitExceededException")
        r = start_voice.handler(self.good(), None)
        self.assertEqual(r["statusCode"], 502)


class Quota(unittest.TestCase):
    """lib/quota.py: atomic per-day counter with a conditional update."""

    def setUp(self):
        from lib import quota
        self.quota = quota
        self.counts = {}

        def update_item(Key, ExpressionAttributeValues, **kw):
            k = (Key["PK"], Key["SK"])
            if self.counts.get(k, 0) >= ExpressionAttributeValues[":limit"]:
                raise err("ConditionalCheckFailedException")
            self.counts[k] = self.counts.get(k, 0) + 1

        fake = mock.MagicMock()
        fake.update_item.side_effect = update_item
        p = mock.patch.object(quota, "table", lambda: fake)
        p.start()
        self.addCleanup(p.stop)

    def test_cap_and_env_override(self):
        with mock.patch.dict(os.environ, {"VOICE_DAILY_LIMIT": "2"}):
            self.assertEqual([self.quota.take("voice") for _ in range(3)], [True, True, False])
        self.assertEqual(self.quota.limit_for("inspect"), 100)

    def test_other_errors_are_raised(self):
        with mock.patch.object(self.quota, "table") as t:
            t.return_value.update_item.side_effect = err("ProvisionedThroughputExceededException")
            with self.assertRaises(ClientError):
                self.quota.take("voice")


JOB = "a" * 32


def poll():
    return {"pathParameters": {"jobId": JOB}}


class GetVoice(unittest.TestCase):
    def setUp(self):
        self.transcribe = mock.MagicMock()
        self.s3 = mock.MagicMock()
        get_voice._transcribe, get_voice._s3 = self.transcribe, self.s3
        self.store = {}

        def get_object(Bucket, Key):
            if Key not in self.store:
                raise err("NoSuchKey")
            return {"Body": mock.MagicMock(read=lambda: self.store[Key])}

        def put_object(Bucket, Key, Body, ContentType):
            self.store[Key] = Body

        self.s3.get_object.side_effect = get_object
        self.s3.put_object.side_effect = put_object
        self.store[f"transcripts/{JOB}.json"] = json.dumps(
            {"results": {"transcripts": [{"transcript": "தக்காளி கிலோ ₹30."}]}}, ensure_ascii=False).encode("utf-8")

    def status(self, s, **extra):
        self.transcribe.get_transcription_job.return_value = {"TranscriptionJob": {"TranscriptionJobStatus": s, **extra}}

    def bedrock_says(self, text):
        return mock.patch.object(bedrock, "client", return_value=mock.MagicMock(converse=mock.MagicMock(
            return_value={"output": {"message": {"content": [{"text": text}]}}})))

    def test_in_progress(self):
        for s in ("QUEUED", "IN_PROGRESS"):
            self.status(s)
            self.assertEqual(body(get_voice.handler(poll(), None)), {"status": "IN_PROGRESS"})

    def test_failed(self):
        self.status("FAILED", FailureReason="bad audio")
        b = body(get_voice.handler(poll(), None))
        self.assertEqual((b["status"], b["reason"]), ("FAILED", "bad audio"))

    def test_completed_extracts_and_caches(self):
        self.status("COMPLETED")
        with self.bedrock_says('```json\n{"item":"Tomato","qty":null,"unit":"kg","price":30,"confidence":0.9}\n```') as p:
            b = body(get_voice.handler(poll(), None))
            self.assertEqual(b["status"], "COMPLETED")
            self.assertEqual(b["transcript"], "தக்காளி கிலோ ₹30.")
            self.assertEqual((b["extracted"]["item"], b["extracted"]["price"], b["extracted"]["unit"]), ("tomato", 30, "kg"))
            self.assertIn(f"results/{JOB}.json", self.store)
            # Second poll: served from the cache, Bedrock not called again.
            b2 = body(get_voice.handler(poll(), None))
            self.assertEqual(b2["extracted"], b["extracted"])
            self.assertEqual(p.return_value.converse.call_count, 1)
            kw = p.return_value.converse.call_args.kwargs
            self.assertEqual(kw["modelId"], "amazon.nova-lite-v1:0")
            self.assertEqual(kw["inferenceConfig"]["temperature"], 0)

    def test_bedrock_failure_returns_transcript_and_is_not_cached(self):
        self.status("COMPLETED")
        with mock.patch.object(bedrock, "client", return_value=mock.MagicMock(
                converse=mock.MagicMock(side_effect=err("AccessDeniedException")))):
            b = body(get_voice.handler(poll(), None))
        self.assertEqual(b["status"], "COMPLETED")
        self.assertIsNone(b["extracted"])
        self.assertEqual(b["transcript"], "தக்காளி கிலோ ₹30.")
        self.assertIn("extractError", b)
        self.assertNotIn(f"results/{JOB}.json", self.store)

    def test_no_price_found(self):
        self.status("COMPLETED")
        with self.bedrock_says('{"item":"tomato","qty":null,"unit":"kg","price":null,"confidence":0.2}'):
            b = body(get_voice.handler(poll(), None))
        self.assertIsNone(b["extracted"])
        self.assertIn("note", b)

    def test_unknown_job_and_bad_id(self):
        self.transcribe.get_transcription_job.side_effect = err("BadRequestException")
        self.assertEqual(get_voice.handler(poll(), None)["statusCode"], 404)
        self.assertEqual(get_voice.handler({"pathParameters": {"jobId": "../etc"}}, None)["statusCode"], 400)
        self.assertEqual(get_voice.handler({}, None)["statusCode"], 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
