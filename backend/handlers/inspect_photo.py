"""POST /inspect -> AI freshness or expiry badge from a photo (CONTEXT.md sections 5 and 6.3).

Body:    {marketId, stallId, item, imageKey, mode: "produce"|"packaged"}
Returns: {badge}

produce:  crate photo -> grade A/B/C, label, bestWithinHrs.
packaged: label photo -> mfgDate / expDate; this Lambda (not the model) sets
          nearExpiry (0-2 days left) and expired (expDate before today, IST).
Writes BADGE#<stallId>#<item> on MKT#<marketId>#<today>, which GET /board returns in badges[].
`item` is required for produce (so the badge sits under that item's price row on the board);
for packaged it is optional and falls back to the product name the model reads.

(Named inspect_photo.py, not inspect.py, so it never shadows Python's built-in `inspect` module.)
"""
import calendar
import os
import re
from datetime import date, datetime
from decimal import Decimal

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from lib.bedrock import invoke_image_json
from lib.db import day_pk, now_iso, response, table, today_ist
from lib.http import parse_body
from lib.prompts import expiry_prompt, freshness_prompt

KEY_RE = re.compile(r"^images/[A-Za-z0-9_-]+\.(jpg|png|webp)$")   # keys made by POST /upload-url
FORMATS = {"jpg": "jpeg", "png": "png", "webp": "webp"}
MAX_IMAGE_BYTES = 3_750_000          # Bedrock Converse image limit (3.75 MB)
NEAR_EXPIRY_DAYS = 2

_s3 = None


def s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


# ---------- small cleaners ----------

def clean_id(value, max_len=64):
    """IDs and item names go into the sort key: no '#', not empty, bounded length."""
    s = str(value or "").strip()
    return s if s and "#" not in s and len(s) <= max_len else None


def clean_item(value):
    s = re.sub(r"\s+", " ", str(value or "").strip().lower())
    return clean_id(s, 40)


def to_int(value, lo, hi):
    try:
        n = int(float(value))
    except (TypeError, ValueError):
        return None
    return max(lo, min(hi, n))


def to_confidence(value):
    try:
        c = float(value)
    except (TypeError, ValueError):
        return None
    return Decimal(str(round(max(0.0, min(1.0, c)), 2)))


def parse_date(value):
    """'YYYY-MM-DD' -> date, else None (the model is told to return null when unsure)."""
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


def add_months(d: date, months: int) -> date:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


# ---------- badge logic (pure, tested offline) ----------

def produce_badge(raw: dict) -> dict:
    grade = str(raw.get("grade") or "").strip().upper()[:1]
    if grade not in ("A", "B", "C"):
        grade = None
    label = str(raw.get("label") or "").strip()[:60] or (f"Grade {grade}" if grade else "Checked")
    reasons = [str(r)[:80] for r in (raw.get("reasons") or []) if r][:3]
    return {
        "grade": grade,
        "label": label,
        "bestWithinHrs": to_int(raw.get("bestWithinHrs"), 0, 168),
        "reasons": reasons,
        "confidence": to_confidence(raw.get("confidence")),
    }


def packaged_badge(raw: dict, today: date) -> dict:
    mfg = parse_date(raw.get("mfgDate"))
    exp = parse_date(raw.get("expDate"))
    months = to_int(raw.get("bestBeforeMonths"), 1, 120)
    if exp is None and mfg is not None and months:
        exp = add_months(mfg, months)          # "best before N months from mfg"

    expired = exp is not None and exp < today
    near = exp is not None and not expired and (exp - today).days <= NEAR_EXPIRY_DAYS
    if exp is None:
        label = "Expiry date not readable"
    elif expired:
        label = "Expired: do not sell"
    elif near:
        days = (exp - today).days
        label = "Expires today" if days == 0 else f"Expires in {days} day" + ("s" if days > 1 else "")
    else:
        label = f"Good until {exp.isoformat()}"
    return {
        "mfgDate": mfg.isoformat() if mfg else None,
        "expDate": exp.isoformat() if exp else None,
        "bestBeforeMonths": months,
        "nearExpiry": near,
        "expired": expired,
        "label": label,
        "rawText": str(raw.get("rawText") or "")[:200],
        "confidence": to_confidence(raw.get("confidence")),
    }


# ---------- handler ----------

def handler(event, context):
    try:
        body = parse_body(event)
    except ValueError:
        return response(400, {"error": "body must be valid JSON"})

    market_id = clean_id(body.get("marketId"))
    stall_id = clean_id(body.get("stallId"))
    mode = body.get("mode")
    image_key = str(body.get("imageKey") or "").strip()
    item = clean_item(body.get("item")) if body.get("item") else None

    if not market_id or not stall_id:
        return response(400, {"error": "marketId and stallId are required (no '#')"})
    if mode not in ("produce", "packaged"):
        return response(400, {"error": 'mode must be "produce" or "packaged"'})
    if mode == "produce" and not item:
        return response(400, {"error": "item is required for produce (e.g. tomato)"})
    m = KEY_RE.match(image_key)
    if not m:
        return response(400, {"error": "imageKey must be a key returned by /upload-url (images/<id>.jpg|png|webp)"})

    try:
        obj = s3().get_object(Bucket=os.environ["BUCKET_NAME"], Key=image_key)
        if obj.get("ContentLength", 0) > MAX_IMAGE_BYTES:
            return response(400, {"error": "photo is too large (max 3.75 MB); resize it first"})
        image = obj["Body"].read()
    except ClientError as e:
        code = e.response["Error"]["Code"]
        if code in ("NoSuchKey", "404"):
            return response(400, {"error": "photo not found; upload it first"})
        print(f"s3 get_object failed: {e}")
        return response(502, {"error": "could not read the photo"})

    model_id = os.environ["VISION_MODEL_ID"]
    today = today_ist()
    prompt = freshness_prompt() if mode == "produce" else expiry_prompt(today)
    try:
        raw = invoke_image_json(model_id, prompt, image, FORMATS[m.group(1)])
    except (ClientError, BotoCoreError, ValueError) as e:
        print(f"vision call failed: {type(e).__name__}: {e}")
        return response(502, {"error": "could not check the photo, please try again"})

    if mode == "produce":
        fields = produce_badge(raw)
    else:
        fields = packaged_badge(raw, date.fromisoformat(today))
        item = item or clean_item(raw.get("product"))
        if not item:
            item = "packet"
    model_item = clean_item(raw.get("item") or raw.get("product"))
    # The page maps common local names (தக்காளி, tamatar...) to English. If a word it doesn't know
    # still arrives (non-English letters), use the English name the model saw, so the badge
    # lands under the right price row on the board.
    if item and not item.isascii() and model_item and model_item.isascii():
        item = model_item

    badge = {
        "item": item,
        "stallId": stall_id,
        "mode": mode,
        **fields,
        "modelItem": model_item,          # what the model thinks it saw (a mismatch is worth a look)
        "imageKey": image_key,
        "model": model_id,
        "checkedAt": now_iso(),
    }
    badge = {k: v for k, v in badge.items() if v is not None and v != []}
    table().put_item(Item={"PK": day_pk(market_id), "SK": f"BADGE#{stall_id}#{item}", **badge})
    return response(200, {"badge": badge})
