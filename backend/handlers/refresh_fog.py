"""refreshFog: every 15 min (EventBridge Scheduler), check fog on each market's feeder highways
and write today's ALERT#FOG row (CONTEXT.md sections 4 and 6.2). Part 2 steps 1-2.

Scheduled event: {}  -> checks every market in env MARKET_IDS (default "demo").
Demo override (direct Lambda invoke, NOT a public URL; see scripts/fog_demo.py):
    {"marketId": "demo", "simulateFog": 150, "simulateCold": 8, "minutes": 120}
    {"marketId": "demo", "clear": true}      # end the simulation and re-check real weather now
A simulation stays in place until `simulatedUntil`, so the 15-min schedule doesn't wipe it mid-recording.

When the effective multiplier changes, every BAND#<item> for today is recomputed, so the board's upper band
widens (or shrinks back) straight away instead of waiting for the next price.
"""
import os
from datetime import datetime, timedelta
from decimal import Decimal

from boto3.dynamodb.conditions import Key

from lib import fog
from lib.db import IST, day_pk, market_pk, now_iso, table
from lib.pricing import recompute_band

DEFAULT_SIM_MINUTES = 120


def to_dynamo(value):
    """floats -> Decimal (DynamoDB rejects float)."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: to_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [to_dynamo(v) for v in value]
    return value


def effective_multiplier(alert):
    if not alert or not alert.get("active"):
        return 1.0
    return max(1.0, float(alert.get("multiplier") or 1))


def read_feeders(meta):
    readings = []
    for p in meta.get("feederPoints") or []:
        try:
            r = fog.fetch_point(float(p["lat"]), float(p["lon"]))
        except Exception as e:  # one failed point shouldn't stop the others
            print(f"open-meteo failed for {p.get('name')}: {e}")
            r = {"visibility": [], "temperature": []}
        readings.append({"name": p.get("name"), **r})
    return readings


def band_items(market_id):
    rows, kwargs = [], {
        "KeyConditionExpression": Key("PK").eq(day_pk(market_id)) & Key("SK").begins_with("BAND#"),
        "ProjectionExpression": "SK",
    }
    while True:
        page = table().query(**kwargs)
        rows.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return [r["SK"].split("#", 1)[1] for r in rows]
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def refresh_market(market_id, simulate_vis=None, simulate_temp=None, minutes=None, clear=False):
    t = table()
    meta = t.get_item(Key={"PK": market_pk(market_id), "SK": "META"}).get("Item")
    if not meta:
        return {"marketId": market_id, "skipped": "no META row"}

    key = {"PK": day_pk(market_id), "SK": "ALERT#FOG"}
    old = t.get_item(Key=key, ConsistentRead=True).get("Item")
    now = datetime.now(IST)
    simulating = simulate_vis is not None or simulate_temp is not None

    # Keep a running demo simulation unless this call starts a new one or clears it.
    if not simulating and not clear and old and old.get("simulated") and old.get("simulatedUntil"):
        if datetime.fromisoformat(old["simulatedUntil"]) > now:
            return {"marketId": market_id, "skipped": "simulation active until " + old["simulatedUntil"]}

    readings = read_feeders(meta)
    if not simulating and not any(r["visibility"] for r in readings):
        return {"marketId": market_id, "skipped": "no weather data (Open-Meteo unreachable)"}

    alert = fog.assess(readings, simulate_vis, simulate_temp)
    row = {**key, **alert, "checkedAt": now_iso()}
    if simulating:
        row["simulatedUntil"] = (now + timedelta(minutes=minutes or DEFAULT_SIM_MINUTES)).isoformat(timespec="seconds")
    t.put_item(Item=to_dynamo(row))

    recomputed = []
    if effective_multiplier(alert) != effective_multiplier(old):
        for item in band_items(market_id):
            if recompute_band(market_id, item):
                recomputed.append(item)

    return {"marketId": market_id, **alert, "recomputed": recomputed}


def handler(event, context):
    event = event if isinstance(event, dict) else {}
    if event.get("marketId"):
        markets = [str(event["marketId"])]
    else:
        markets = [m.strip() for m in os.environ.get("MARKET_IDS", "demo").split(",") if m.strip()]

    results = [
        refresh_market(
            m,
            simulate_vis=event.get("simulateFog"),
            simulate_temp=event.get("simulateCold"),
            minutes=event.get("minutes"),
            clear=bool(event.get("clear")),
        )
        for m in markets
    ]
    print(results)
    return {"results": results}
