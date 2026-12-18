"""Shared DynamoDB helpers for MandiPulse (single table, see CONTEXT.md section 4)."""
import base64
import json
import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3

IST = timezone(timedelta(hours=5, minutes=30))

_table = None


def table():
    """Return the MandiPulse DynamoDB table (created once per Lambda container)."""
    global _table
    if _table is None:
        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def today_ist() -> str:
    """Today's date in India, as yyyy-mm-dd (markets run on IST)."""
    return datetime.now(IST).strftime("%Y-%m-%d")


def now_iso() -> str:
    return datetime.now(IST).isoformat(timespec="seconds")


def day_pk(market_id: str, date: str | None = None) -> str:
    return f"MKT#{market_id}#{date or today_ist()}"


def market_pk(market_id: str) -> str:
    return f"MARKET#{market_id}"


def _to_json(o):
    if isinstance(o, Decimal):
        return int(o) if o == o.to_integral_value() else float(o)
    raise TypeError(f"Not JSON serializable: {type(o)}")


def response(status: int, body: dict) -> dict:
    """HTTP API (payload v2) response with JSON body. CORS headers come from the API config."""
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body, default=_to_json, ensure_ascii=False),
    }


def parse_body(event) -> dict:
    """JSON body of an HTTP API request ({} if empty or invalid)."""
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    try:
        body = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {}
    return body if isinstance(body, dict) else {}
