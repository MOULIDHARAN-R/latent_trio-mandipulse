"""POST /voice -> start an Amazon Transcribe batch job for an uploaded clip (CONTEXT.md section 5).

Body: {"marketId", "stallId", "lang", "audioKey"}
Returns: {"jobId": "..."}

Batch is used for every language, because Tamil and Telugu are batch-only (CONTEXT.md section 3).
The transcript JSON is written to our own bucket at transcripts/<jobId>.json.
"""
import os
import uuid

import boto3

from lib.db import parse_body, response

# Vendor's language choice -> Transcribe language code. Accepts "ta" or "ta-IN".
LANGUAGES = {"ta": "ta-IN", "hi": "hi-IN", "te": "te-IN", "en": "en-IN"}

# File extension -> Transcribe MediaFormat
MEDIA_FORMATS = {"webm": "webm", "ogg": "ogg", "mp4": "mp4", "m4a": "m4a",
                 "mp3": "mp3", "wav": "wav", "flac": "flac"}

_transcribe = boto3.client("transcribe")


def handler(event, context):
    body = parse_body(event)
    market_id = body.get("marketId")
    stall_id = body.get("stallId")
    audio_key = body.get("audioKey") or ""
    lang = LANGUAGES.get((body.get("lang") or "").split("-")[0].lower())

    if not market_id or not stall_id:
        return response(400, {"error": "marketId and stallId are required"})
    if not lang:
        return response(400, {"error": "lang must be one of ta, hi, te, en"})
    if not audio_key.startswith("audio/"):
        return response(400, {"error": "audioKey must be a key returned by /upload-url (audio/...)"})

    bucket = os.environ["BUCKET_NAME"]
    job_id = f"mp-{uuid.uuid4().hex}"
    params = {
        "TranscriptionJobName": job_id,
        "LanguageCode": lang,
        "Media": {"MediaFileUri": f"s3://{bucket}/{audio_key}"},
        "OutputBucketName": bucket,
        "OutputKey": f"transcripts/{job_id}.json",
    }
    fmt = MEDIA_FORMATS.get(audio_key.rsplit(".", 1)[-1].lower())
    if fmt:
        params["MediaFormat"] = fmt

    try:
        _transcribe.start_transcription_job(**params)
    except _transcribe.exceptions.BadRequestException as e:
        print(f"Transcribe rejected job: {e}")
        return response(400, {"error": "Transcribe could not start this job", "detail": str(e)})

    print(f"Started {job_id} lang={lang} key={audio_key} market={market_id} stall={stall_id}")
    return response(200, {"jobId": job_id})
