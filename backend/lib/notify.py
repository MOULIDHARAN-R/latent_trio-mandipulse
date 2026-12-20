"""SNS email alerts for evening clearance (Part 3 step 1).

Every message carries a `marketId` message attribute. Each email subscription has a filter policy on it
({"marketId": ["demo"]}), so a shopper only gets alerts for the market they subscribed to.
A failed publish never breaks the request: the board still shows the clearance, the caller gets False.
"""
import os
from urllib.parse import quote

import boto3
from botocore.exceptions import BotoCoreError, ClientError

_sns = None


def sns():
    global _sns
    if _sns is None:
        _sns = boto3.client("sns")
    return _sns


def board_url(market_id):
    base = os.environ.get("BOARD_URL", "").strip()
    return f"{base}?market={quote(market_id)}" if base else ""


def ascii_subject(text):
    """SNS email subjects must be ASCII, one line, under 100 characters."""
    s = "".join(c if 32 <= ord(c) < 127 else " " for c in str(text))
    return " ".join(s.split())[:99] or "MandiPulse alert"


def publish(market_id, subject, message):
    """Send one alert to the subscribers of `market_id`. Returns True if SNS accepted it."""
    arn = os.environ.get("TOPIC_ARN")
    if not arn:
        print("TOPIC_ARN not set; skipping SNS publish")
        return False
    try:
        sns().publish(
            TopicArn=arn,
            Subject=ascii_subject(subject),
            Message=message,
            MessageAttributes={"marketId": {"DataType": "String", "StringValue": market_id}},
        )
        return True
    except (ClientError, BotoCoreError) as e:
        print(f"sns publish failed: {e}")
        return False
