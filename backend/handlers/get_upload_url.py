"""POST /upload-url -> presigned S3 PUT for an audio clip or a photo (CONTEXT.md section 5).

Body:    {kind: "audio" | "image", contentType}
Returns: {url, key}   (URL valid 5 minutes)

The browser must PUT the file with the SAME Content-Type header it asked for here.
"""
import os
import uuid

import boto3
from botocore.config import Config

from lib.db import response
from lib.http import parse_body

# contentType (without ;codecs=...) -> file extension. Transcribe accepts WebM/Ogg as is.
AUDIO_TYPES = {
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "mp4",
    "audio/x-m4a": "m4a",
    "audio/m4a": "m4a",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/flac": "flac",
}
IMAGE_TYPES = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}
EXPIRES_SECONDS = 300

_s3 = None


def s3():
    """S3 client pinned to the regional endpoint + SigV4 so browser PUTs don't hit a redirect."""
    global _s3
    if _s3 is None:
        region = os.environ.get("AWS_REGION", "ap-southeast-2")
        _s3 = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=f"https://s3.{region}.amazonaws.com",
            config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
        )
    return _s3


def handler(event, context):
    try:
        body = parse_body(event)
    except ValueError:
        return response(400, {"error": "body must be valid JSON"})

    kind = body.get("kind")
    content_type = str(body.get("contentType") or "").split(";")[0].strip().lower()

    if kind == "audio":
        allowed, prefix = AUDIO_TYPES, "audio"
    elif kind == "image":
        allowed, prefix = IMAGE_TYPES, "images"
    else:
        return response(400, {"error": 'kind must be "audio" or "image"'})

    ext = allowed.get(content_type)
    if not ext:
        return response(400, {"error": f"unsupported contentType for {kind}: {content_type or 'missing'}",
                              "allowed": sorted(allowed)})

    key = f"{prefix}/{uuid.uuid4().hex}.{ext}"
    url = s3().generate_presigned_url(
        "put_object",
        Params={"Bucket": os.environ["BUCKET_NAME"], "Key": key, "ContentType": content_type},
        ExpiresIn=EXPIRES_SECONDS,
        HttpMethod="PUT",
    )
    return response(200, {"url": url, "key": key, "contentType": content_type})
