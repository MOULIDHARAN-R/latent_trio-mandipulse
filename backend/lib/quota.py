"""Daily caps on the endpoints that cost money or send email (Transcribe for /voice, Bedrock vision for
/inspect, SNS email for /clearance and /subscribe).

The API is public with no login, so API throttling alone isn't enough: even 1 request a second all day
would blow the $20/month spend limit and take the live demo down. A per-day counter in DynamoDB
(PK QUOTA#<yyyy-mm-dd>, SK <kind>) puts a hard ceiling on the daily cost. Limits are env vars
(VOICE_DAILY_LIMIT, INSPECT_DAILY_LIMIT), so they can be raised on recording day without code changes.
"""
import os

from botocore.exceptions import ClientError

from lib.db import table, today_ist

# clearance: each post emails every subscriber. subscribe: each call makes AWS send a confirmation
# email, so a low cap stops anyone using our API to spam strangers' inboxes.
DEFAULTS = {"voice": 150, "inspect": 100, "clearance": 50, "subscribe": 20}


def limit_for(kind):
    try:
        return int(os.environ.get(f"{kind.upper()}_DAILY_LIMIT", DEFAULTS[kind]))
    except ValueError:
        return DEFAULTS[kind]


def take(kind):
    """Count one use of `kind` today. Returns True if allowed, False if today's cap is reached."""
    limit = limit_for(kind)
    try:
        table().update_item(
            Key={"PK": f"QUOTA#{today_ist()}", "SK": kind},
            UpdateExpression="ADD #c :one",
            ConditionExpression="attribute_not_exists(#c) OR #c < :limit",
            ExpressionAttributeNames={"#c": "count"},
            ExpressionAttributeValues={":one": 1, ":limit": limit},
        )
        return True
    except ClientError as e:
        if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
            return False
        raise
