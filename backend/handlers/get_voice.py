"""GET /voice/{jobId} -> Transcribe status, and once done the transcript + extracted price.

Returns: {"status": "IN_PROGRESS" | "COMPLETED" | "FAILED",
          "transcript"?: "...", "extracted"?: {"item", "qty", "unit", "price", "confidence"}}

The frontend polls this every ~2 s and stops at COMPLETED or FAILED.
If Bedrock fails, it still returns the transcript with extracted = null, so the vendor
can fill in the confirm card by hand (the confirm card is always shown before saving).
"""
import json
import os
import re

import boto3

from lib.bedrock import ask_json
from lib.db import response
from lib.prompts import price_prompt

UNITS = {
    "kg": "kg", "kilo": "kg", "kilos": "kg", "kgs": "kg", "kilogram": "kg",
    "g": "g", "gm": "g", "gram": "g", "grams": "g",
    "piece": "piece", "pieces": "piece", "pc": "piece",
    "bunch": "bunch", "kattu": "bunch",
    "dozen": "dozen", "litre": "litre", "liter": "litre", "l": "litre",
    "packet": "packet", "pack": "packet",
}

_transcribe = boto3.client("transcribe")
_s3 = boto3.client("s3")


def _number(v):
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


def _clean(raw: dict) -> dict:
    """Normalise the model's JSON to {item, qty, unit, price, confidence}."""
    item = str(raw.get("item") or "").strip().lower() or None
    unit = UNITS.get(str(raw.get("unit") or "").strip().lower(), "kg")
    return {
        "item": item,
        "qty": _number(raw.get("qty")),
        "unit": unit,
        "price": _number(raw.get("price")),
        "confidence": _number(raw.get("confidence")),
    }


def handler(event, context):
    job_id = (event.get("pathParameters") or {}).get("jobId") or ""
    if not re.fullmatch(r"mp-[0-9a-f]{32}", job_id):
        return response(400, {"error": "unknown jobId"})

    try:
        job = _transcribe.get_transcription_job(TranscriptionJobName=job_id)["TranscriptionJob"]
    except _transcribe.exceptions.BadRequestException:
        return response(404, {"error": "job not found"})

    status = job["TranscriptionJobStatus"]  # QUEUED | IN_PROGRESS | COMPLETED | FAILED
    if status in ("QUEUED", "IN_PROGRESS"):
        return response(200, {"status": "IN_PROGRESS"})
    if status == "FAILED":
        print(f"{job_id} failed: {job.get('FailureReason')}")
        return response(200, {"status": "FAILED", "error": job.get("FailureReason")})

    obj = _s3.get_object(Bucket=os.environ["BUCKET_NAME"], Key=f"transcripts/{job_id}.json")
    data = json.loads(obj["Body"].read())
    transcript = " ".join(t["transcript"] for t in data["results"]["transcripts"]).strip()

    result = {"status": "COMPLETED", "transcript": transcript, "extracted": None}
    if transcript:
        try:
            result["extracted"] = _clean(ask_json(price_prompt(transcript)))
        except Exception as e:  # Bedrock or JSON error: vendor fills the card by hand
            print(f"{job_id} extraction failed: {type(e).__name__}: {e}")
            result["extractError"] = "Could not read the price. Please type it."
    print(f"{job_id} transcript={transcript!r} extracted={result['extracted']}")
    return response(200, result)
