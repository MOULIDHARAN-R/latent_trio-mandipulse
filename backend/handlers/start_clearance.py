"""startClearance: at 4:00 PM IST (EventBridge Scheduler) open evening clearance for each market
(CONTEXT.md sections 3, 4 and Part 3 step 1).

Scheduled event: {}  -> every market in env MARKET_IDS (default "demo") goes to CLEARANCE.
Demo switch (direct Lambda invoke, NOT a public URL; see scripts/clearance_demo.py):
    {"marketId": "demo"}                      # CLEARANCE now + email subscribers
    {"marketId": "demo", "notify": false}     # CLEARANCE now, no email
    {"marketId": "demo", "mode": "NORMAL"}    # back to NORMAL and remove today's flash crates

Writes today's MODE row {mode, startedAt}. The row is per IST day, so the next day starts NORMAL by itself.
Subscribers are emailed only when a market actually switches to CLEARANCE (never twice in one day).
"""
import os

from boto3.dynamodb.conditions import Key

from lib import notify
from lib.db import day_pk, market_pk, now_iso, table


def clear_crates(market_id):
    """Delete today's CLEAR#<stall>#<item> rows (used when clearance is switched off)."""
    t = table()
    kwargs = {
        "KeyConditionExpression": Key("PK").eq(day_pk(market_id)) & Key("SK").begins_with("CLEAR#"),
        "ProjectionExpression": "PK, SK",
    }
    removed = 0
    while True:
        page = t.query(**kwargs)
        for r in page.get("Items", []):
            if not r["SK"].startswith("CLEAR#"):
                continue
            t.delete_item(Key={"PK": r["PK"], "SK": r["SK"]})
            removed += 1
        if "LastEvaluatedKey" not in page:
            return removed
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def set_mode(market_id, mode, send_email=True):
    t = table()
    meta = t.get_item(Key={"PK": market_pk(market_id), "SK": "META"}).get("Item")
    if not meta:
        return {"marketId": market_id, "skipped": "no META row"}

    key = {"PK": day_pk(market_id), "SK": "MODE"}
    old = (t.get_item(Key=key, ConsistentRead=True).get("Item") or {}).get("mode", "NORMAL")

    if mode == "NORMAL":
        t.put_item(Item={**key, "mode": "NORMAL", "endedAt": now_iso()})
        return {"marketId": market_id, "mode": "NORMAL", "cratesRemoved": clear_crates(market_id)}

    if old == "CLEARANCE":
        return {"marketId": market_id, "mode": "CLEARANCE", "notified": False, "note": "already in CLEARANCE today"}

    t.put_item(Item={**key, "mode": "CLEARANCE", "startedAt": now_iso()})
    notified = False
    if send_email:
        name = meta.get("name") or market_id
        url = notify.board_url(market_id)
        notified = notify.publish(
            market_id,
            f"Evening clearance is open at {name}",
            f"Evening clearance is open at {name}.\n\n"
            "Vendors are listing end-of-day stock at a discount. Buy fresh produce for less and help cut food waste."
            + (f"\n\nLive board: {url}" if url else ""),
        )
    return {"marketId": market_id, "mode": "CLEARANCE", "notified": notified}


def handler(event, context):
    event = event if isinstance(event, dict) else {}
    if event.get("marketId"):
        markets = [str(event["marketId"])]
    else:
        markets = [m.strip() for m in os.environ.get("MARKET_IDS", "demo").split(",") if m.strip()]

    mode = "NORMAL" if str(event.get("mode", "CLEARANCE")).upper() == "NORMAL" else "CLEARANCE"
    send_email = event.get("notify", True) is not False
    results = [set_mode(m, mode, send_email) for m in markets]
    print(results)
    return {"results": results}
