"""POST /upload-url -> presigned S3 PUT URL for a voice clip or photo (CONTEXT.md section 5).

Body: {"kind": "audio" | "image", "contentType": "audio/webm"}
Returns: {"url": "...", "key": "audio/2026-12-18/<uuid>.webm"}

The browser must PUT the file to `url` with the SAME Content-Type header it sent here.
"""
import os
import uuid

import boto3
from botocore.config import Config

from lib.db import parse_body, response, today_ist

URL_EXPIRES_SECONDS = 300  # 5 minutes

# Content type (without ";codecs=...") -> file extension
EXTENSIONS = {
    "audio": {
        "audio/webm": "webm", "audio/ogg": "ogg", "audio/mp4": "mp4", "audio/x-m4a": "m4a",
        "audio/m4a": "m4a", "audio/mpeg": "mp3", "audio/mp3": "mp3", "audio/wav": "wav",
        "audio/x-wav": "wav", "audio/wave": "wav", "audio/flac": "flac",
    },
    "image": {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"},
}

_region = os.environ.get("AWS_REGION", "ap-southeast-2")
# Regional endpoint + SigV4: avoids a redirect (which breaks CORS) on new buckets.
_s3 = boto3.client(
    "s3",
    region_name=_region,
    endpoint_url=f"https://s3.{_region}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)


def handler(event, context):
    body = parse_body(event)
    kind = body.get("kind")
    content_type = (body.get("contentType") or "").strip().lower()

    if kind not in EXTENSIONS:
        return response(400, {"error": 'kind must be "audio" or "image"'})
    ext = EXTENSIONS[kind].get(content_type.split(";")[0].strip())
    if not ext:
        allowed = ", ".join(EXTENSIONS[kind])
        return response(400, {"error": f"contentType not supported for {kind}. Use one of: {allowed}"})

    key = f"{kind}/{today_ist()}/{uuid.uuid4().hex}.{ext}"
    url = _s3.generate_presigned_url(
        "put_object",
        Params={"Bucket": os.environ["BUCKET_NAME"], "Key": key, "ContentType": content_type},
        ExpiresIn=URL_EXPIRES_SECONDS,
    )
    return response(200, {"url": url, "key": key})
