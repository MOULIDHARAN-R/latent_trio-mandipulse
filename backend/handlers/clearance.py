"""POST /clearance -> a vendor lists an evening "flash clear" crate (CONTEXT.md section 5, Part 3 step 1).

Body:    {marketId, stallId, item, qty, unit, price, discountPct}
Returns: {ok, crate, notified}

Only while today's MODE is CLEARANCE (409 otherwise). An item whose BADGE#<stallId>#<item> says `expired`
is refused: expired food never appears in clearance (section 6.3). Writes CLEAR#<stallId>#<item>
(a new post overwrites it) and emails the market's subscribers through SNS.
"""
from lib import notify, quota
from lib.db import day_pk, market_pk, now_iso, response, table
from lib.http import parse_body
from handlers.submit_price import MAX_PRICE, UNITS, clean_id, to_number


def fmt_num(d):
    return str(int(d)) if d == d.to_integral_value() else f"{d.normalize():f}"


def handler(event, context):
    try:
        body = parse_body(event)
    except ValueError:
        return response(400, {"error": "body must be valid JSON"})

    market_id = clean_id(body.get("marketId"))
    stall_id = clean_id(body.get("stallId"))
    item = clean_id(str(body.get("item") or "").strip().lower())
    if not market_id or not stall_id or not item:
        return response(400, {"error": "marketId, stallId and item are required (no '#', max 64 chars)"})

    price = to_number(body.get("price"))
    if price is None or not (0 < price <= MAX_PRICE):
        return response(400, {"error": f"price must be a number between 0 and {MAX_PRICE}"})

    discount = to_number(body.get("discountPct"))
    if discount is None or discount != discount.to_integral_value() or not (1 <= discount <= 90):
        return response(400, {"error": "discountPct must be a whole number from 1 to 90"})

    qty = to_number(body.get("qty"))
    if body.get("qty") not in (None, "") and (qty is None or qty <= 0):
        return response(400, {"error": "qty must be a positive number or null"})

    unit = str(body.get("unit") or "kg").strip().lower()
    if unit not in UNITS:
        return response(400, {"error": "unit must be one of " + ", ".join(sorted(UNITS))})

    t = table()
    pk = day_pk(market_id)
    mode = (t.get_item(Key={"PK": pk, "SK": "MODE"}, ConsistentRead=True).get("Item") or {}).get("mode")
    if mode != "CLEARANCE":
        return response(409, {"error": "evening clearance isn't open at this market right now", "mode": mode or "NORMAL"})

    badge = t.get_item(Key={"PK": pk, "SK": f"BADGE#{stall_id}#{item}"}).get("Item") or {}
    if badge.get("expired"):
        return response(400, {"error": "this item's photo check says it is expired, so it can't be sold in clearance",
                              "expired": True})

    if not quota.take("clearance"):
        return response(429, {"error": "today's clearance limit for this demo is used up"})

    crate = {
        "item": item,
        "stallId": stall_id,
        "unit": unit,
        "price": price,
        "discountPct": int(discount),
        "postedAt": now_iso(),
    }
    if qty is not None:
        crate["qty"] = qty
    if badge.get("label"):
        crate["badge"] = str(badge["label"])[:80]
    t.put_item(Item={"PK": pk, "SK": f"CLEAR#{stall_id}#{item}", **crate})

    meta = t.get_item(Key={"PK": market_pk(market_id), "SK": "META"}).get("Item") or {}
    name = meta.get("name") or market_id
    amount = f"{fmt_num(qty)} {unit} at " if qty is not None else ""
    url = notify.board_url(market_id)
    message = (f"⚡ {item}: {amount}₹{fmt_num(price)}/{unit} ({int(discount)}% off), stall {stall_id}, {name}."
               + (f" Live board: {url}" if url else ""))
    notified = notify.publish(market_id, f"Flash clear: {item} {int(discount)}% off at {name}", message)

    return response(200, {"ok": True, "crate": crate, "notified": notified})
