"""GET /voice/{jobId} -> Transcribe job status; when done, transcript + Bedrock price extraction.

Returns {status: "IN_PROGRESS" | "COMPLETED" | "FAILED", transcript?, extracted?: {item, qty, unit, price}}
(CONTEXT.md section 5). The frontend polls this every ~2 s and shows "Processing... ~10-20 s".

The extraction result is cached in S3 (results/<jobId>.json) so repeated polls never call Bedrock twice.
If Bedrock fails or finds no price, the transcript is still returned with extracted = null so the
vendor can fix it on the typed fallback form (confirm-and-edit is always shown).
"""
import json
import os
import re

import boto3
from botocore.exceptions import ClientError

from lib.bedrock import extract_price
from lib.db import response

JOB_RE = re.compile(r"^[a-f0-9]{32}$")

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


def _read_json(key):
    obj = s3().get_object(Bucket=os.environ["BUCKET_NAME"], Key=key)
    return json.loads(obj["Body"].read().decode("utf-8"))


def _cached_result(job_id):
    try:
        return _read_json(f"results/{job_id}.json")
    except ClientError as e:
        if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return None
        raise


def _transcript_text(job_id):
    data = _read_json(f"transcripts/{job_id}.json")
    transcripts = (data.get("results") or {}).get("transcripts") or [{}]
    return (transcripts[0].get("transcript") or "").strip()


def handler(event, context):
    job_id = (event.get("pathParameters") or {}).get("jobId", "")
    if not JOB_RE.match(job_id):
        return response(400, {"error": "invalid jobId"})

    try:
        job = transcribe().get_transcription_job(TranscriptionJobName=job_id)["TranscriptionJob"]
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code in ("BadRequestException", "NotFoundException"):
            return response(404, {"error": "job not found"})
        print(f"get_transcription_job failed: {e}")
        return response(502, {"error": "could not read job", "detail": code})

    status = job["TranscriptionJobStatus"]
    if status in ("QUEUED", "IN_PROGRESS"):
        return response(200, {"status": "IN_PROGRESS"})
    if status == "FAILED":
        return response(200, {"status": "FAILED", "reason": job.get("FailureReason", "unknown")})

    # COMPLETED
    cached = _cached_result(job_id)
    if cached is not None:
        return response(200, {"status": "COMPLETED", **cached})

    transcript = _transcript_text(job_id)
    extracted, extract_error = None, None
    try:
        extracted = extract_price(transcript)
    except Exception as e:  # Bedrock throttling/denied/bad JSON: degrade to the typed form
        print(f"price extraction failed: {type(e).__name__}: {e}")
        extract_error = type(e).__name__

    result = {"transcript": transcript, "extracted": extracted}
    if extracted is None and not extract_error:
        result["note"] = "no price found in the transcript"
    if extract_error is None:
        # Cache only clean results, so a temporary Bedrock error is retried on the next poll.
        s3().put_object(
            Bucket=os.environ["BUCKET_NAME"],
            Key=f"results/{job_id}.json",
            Body=json.dumps(result, ensure_ascii=False).encode("utf-8"),
            ContentType="application/json",
        )
    else:
        result["extractError"] = extract_error
    return response(200, {"status": "COMPLETED", **result})
