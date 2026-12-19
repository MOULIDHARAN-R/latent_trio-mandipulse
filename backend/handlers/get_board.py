"""GET /board/{marketId} -> today's public price board (CONTEXT.md section 5)."""
from boto3.dynamodb.conditions import Key

from lib.db import day_pk, market_pk, now_iso, response, table


def handler(event, context):
    market_id = (event.get("pathParameters") or {}).get("marketId")
    if not market_id:
        return response(400, {"error": "marketId is required"})

    t = table()

    # Market meta (name, location, feeder points)
    meta = t.get_item(Key={"PK": market_pk(market_id), "SK": "META"}).get("Item")

    # Everything for this market today: BAND#, BADGE#, ALERT#FOG, MODE, CLEAR#
    rows = []
    kwargs = {"KeyConditionExpression": Key("PK").eq(day_pk(market_id))}
    while True:
        page = t.query(**kwargs)
        rows.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            break
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]

    items, badges, clearance = [], [], []
    mode, fog = "NORMAL", None
    for r in rows:
        sk = r["SK"]
        if sk.startswith("BAND#"):
            items.append({
                "item": sk.split("#", 1)[1],
                "unit": r.get("unit", "kg"),
                "low": r.get("low"),
                "high": r.get("high"),
                "median": r.get("median"),
                "n": r.get("n"),
                "fogApplied": r.get("fogApplied", False),
                "updatedAt": r.get("updatedAt"),
            })
        elif sk.startswith("BADGE#"):
            badges.append({k: v for k, v in r.items() if k not in ("PK", "SK")})
        elif sk.startswith("CLEAR#"):
            clearance.append({k: v for k, v in r.items() if k not in ("PK", "SK")})
        elif sk == "ALERT#FOG":
            fog = {k: v for k, v in r.items() if k not in ("PK", "SK")}
        elif sk == "MODE":
            mode = r.get("mode", "NORMAL")

    items.sort(key=lambda x: x["item"])
    market = None
    if meta:
        market = {"id": market_id, "name": meta.get("name"), "lat": meta.get("lat"), "lon": meta.get("lon")}

    return response(200, {
        "market": market or {"id": market_id},
        "mode": mode,
        "fog": fog,
        "items": items,
        "badges": badges,
        "clearance": clearance,
        "updatedAt": now_iso(),
    })
