"""POST /subscribe -> email alerts for one market's evening clearance (CONTEXT.md section 5, Part 3 step 1).

Body:    {marketId, email}
Returns: {ok}

Creates an SNS email subscription with a filter policy on marketId, so the shopper only gets that market's
alerts. AWS emails a "Confirm subscription" link first; nothing is delivered until it is clicked.
Writes MARKET#<marketId> / SUB#<email> {email, createdAt}. The email is never logged or returned.
"""
import json
import os
import re

from botocore.exceptions import BotoCoreError, ClientError

from lib import notify, quota
from lib.db import market_pk, now_iso, response, table
from lib.http import parse_body
from handlers.submit_price import clean_id

EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}$")


def clean_email(value):
    s = str(value or "").strip().lower()
    return s if len(s) <= 254 and EMAIL_RE.fullmatch(s) else None


def handler(event, context):
    try:
        body = parse_body(event)
    except ValueError:
        return response(400, {"error": "body must be valid JSON"})

    market_id = clean_id(body.get("marketId"))
    email = clean_email(body.get("email"))
    if not market_id:
        return response(400, {"error": "marketId is required"})
    if not email:
        return response(400, {"error": "enter a valid email address"})

    t = table()
    if not t.get_item(Key={"PK": market_pk(market_id), "SK": "META"}).get("Item"):
        return response(404, {"error": "unknown market"})

    if not quota.take("subscribe"):
        return response(429, {"error": "too many sign-ups today; please try again tomorrow"})

    try:
        res = notify.sns().subscribe(
            TopicArn=os.environ["TOPIC_ARN"],
            Protocol="email",
            Endpoint=email,
            Attributes={"FilterPolicy": json.dumps({"marketId": [market_id]})},
            ReturnSubscriptionArn=True,
        )
    except ClientError as e:
        code = e.response["Error"]["Code"]
        print(f"sns subscribe failed: {code}")          # never log the address
        if code == "InvalidParameter":
            return response(400, {"error": "this email is already signed up for alerts from another market"})
        return response(502, {"error": "couldn't sign you up right now; try again later"})
    except BotoCoreError as e:
        print(f"sns subscribe failed: {type(e).__name__}")
        return response(502, {"error": "couldn't sign you up right now; try again later"})

    print("subscribed:", bool(res.get("SubscriptionArn")))
    t.put_item(Item={"PK": market_pk(market_id), "SK": f"SUB#{email}", "email": email, "createdAt": now_iso()})
    return response(200, {"ok": True})
