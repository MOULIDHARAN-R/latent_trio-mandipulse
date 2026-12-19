"""POST /voice -> start an Amazon Transcribe batch job for an uploaded clip (CONTEXT.md section 5).

Body:    {marketId, stallId, lang, audioKey}
Returns: {jobId}

Batch jobs are used for every language (Tamil and Telugu are batch only), so there is one code path.
The transcript is written to our own bucket at transcripts/<jobId>.json.
"""
import os
import re
import uuid

import boto3
from botocore.exceptions import ClientError

from lib import quota
from lib.db import response
from lib.http import parse_body

# Short code the app may send -> Transcribe language code.
LANGS = {"ta": "ta-IN", "hi": "hi-IN", "te": "te-IN", "en": "en-IN"}
SUPPORTED = set(LANGS.values())

# File extension -> Transcribe MediaFormat.
MEDIA_FORMATS = {
    "webm": "webm", "ogg": "ogg", "mp3": "mp3", "mp4": "mp4",
    "m4a": "mp4", "wav": "wav", "flac": "flac",
}

KEY_RE = re.compile(r"^audio/[A-Za-z0-9_-]+\.([a-z0-9]+)$")

# Transcribe bills per minute of audio. The page stops recording at 15 s (a clip is ~50-250 KB), but the
# server must not trust that: a 4-hour file would cost dollars in one call. 300 KB is ~10x a normal clip.
MAX_AUDIO_BYTES = 300_000

_transcribe = None
_s3 = None


def transcribe():
    global _transcribe
    if _transcribe is None:
        _transcribe = boto3.client("transcribe")
    return _transcribe


def s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def normalize_lang(lang):
    lang = str(lang or "").strip()
    if lang.lower() in LANGS:
        return LANGS[lang.lower()]
    # Accept "ta-IN" in any capitalization
    parts = lang.split("-")
    if len(parts) == 2:
        candidate = f"{parts[0].lower()}-{parts[1].upper()}"
        if candidate in SUPPORTED:
            return candidate
    return None


def handler(event, context):
    try:
        body = parse_body(event)
    except ValueError:
        return response(400, {"error": "body must be valid JSON"})

    market_id = str(body.get("marketId") or "").strip()
    stall_id = str(body.get("stallId") or "").strip()
    audio_key = str(body.get("audioKey") or "").strip()
    lang = normalize_lang(body.get("lang"))

    if not market_id or not stall_id:
        return response(400, {"error": "marketId and stallId are required"})
    if not lang:
        return response(400, {"error": "lang must be one of ta-IN, hi-IN, te-IN, en-IN",
                              "allowed": sorted(SUPPORTED)})
    m = KEY_RE.match(audio_key)
    if not m or m.group(1) not in MEDIA_FORMATS:
        return response(400, {"error": "audioKey must be a key returned by /upload-url (audio/<id>.<ext>)"})

    bucket = os.environ["BUCKET_NAME"]
    try:
        size = s3().head_object(Bucket=bucket, Key=audio_key).get("ContentLength", 0)
    except ClientError as e:
        if e.response["Error"]["Code"] in ("NoSuchKey", "404", "NotFound"):
            return response(400, {"error": "audio not found; upload it first"})
        print(f"head_object failed: {e}")
        return response(502, {"error": "could not read the audio"})
    if size <= 0 or size > MAX_AUDIO_BYTES:
        return response(400, {"error": "audio must be a short clip (max about 15 seconds)"})

    if not quota.take("voice"):
        return response(429, {"error": "today's voice limit for this demo is used up; type the price instead"})

    job_id = uuid.uuid4().hex
    try:
        transcribe().start_transcription_job(
            TranscriptionJobName=job_id,
            LanguageCode=lang,
            MediaFormat=MEDIA_FORMATS[m.group(1)],
            Media={"MediaFileUri": f"s3://{bucket}/{audio_key}"},
            OutputBucketName=bucket,
            OutputKey=f"transcripts/{job_id}.json",
        )
    except ClientError as e:
        print(f"start_transcription_job failed: {e}")
        return response(502, {"error": "could not start transcription", "detail": e.response["Error"]["Code"]})

    return response(200, {"jobId": job_id})
