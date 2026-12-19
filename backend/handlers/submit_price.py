"""POST /prices -> save a confirmed vendor price and return the updated band (CONTEXT.md section 5).

Body:    {marketId, stallId, item, qty, unit, price, lang, transcript}
Returns: {band: {item, unit, low, high, median, n, fogApplied, updatedAt}, priceWarning}

The vendor has already seen and confirmed the price on the confirm card, so this only validates and saves.
`priceWarning` is true when the price is far from the median (e.g. Transcribe heard 99 instead of 9),
so the page can show a "check this price" warning.
"""
import hashlib
from decimal import Decimal, InvalidOperation

from lib.db import day_pk, now_iso, response, table
from lib.http import parse_body
from lib.pricing import recompute_band

UNITS = {"kg", "g", "piece", "bunch", "dozen", "litre", "packet"}
MAX_PRICE = 100000


def to_number(value):
    """Decimal for DynamoDB, or None if value is not a finite number."""
    if isinstance(value, bool) or value is None or value == "":
        return None
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() else None


def source_id(event):
    """Short one-way hash of the caller's IP (API Gateway's TCP peer, so it can't be faked with a header).

    pricing.pick_prices() counts at most a few stalls per source, so one phone/laptop can't invent many
    stalls to drag the band. Hashed, so the raw IP is never stored.
    """
    ip = ((event.get("requestContext") or {}).get("http") or {}).get("sourceIp")
    return hashlib.sha256(f"mandipulse:{ip}".encode()).hexdigest()[:12] if ip else None


def clean_id(value):
    """IDs and item names go into the sort key, so '#' is not allowed."""
    s = str(value or "").strip()
    return s if s and "#" not in s and len(s) <= 64 else None


def handler(event, context):
    try:
        body = parse_body(event)
    except ValueError:
        return response(400, {"error": "body must be valid JSON"})

    market_id = clean_id(body.get("marketId"))
    stall_id = clean_id(body.get("stallId"))
    item = clean_id(str(body.get("item") or "").lower())
    if not market_id or not stall_id or not item:
        return response(400, {"error": "marketId, stallId and item are required (no '#', max 64 chars)"})

    price = to_number(body.get("price"))
    if price is None or not (0 < price <= MAX_PRICE):
        return response(400, {"error": f"price must be a number between 0 and {MAX_PRICE}"})

    qty = to_number(body.get("qty"))
    if body.get("qty") not in (None, "") and (qty is None or qty <= 0):
        return response(400, {"error": "qty must be a positive number or null"})

    unit = str(body.get("unit") or "kg").strip().lower()
    if unit not in UNITS:
        return response(400, {"error": "unit must be one of " + ", ".join(sorted(UNITS))})

    ts = now_iso()
    row = {
        "PK": day_pk(market_id),
        "SK": f"PRICE#{item}#{ts}#{stall_id}",
        "item": item,
        "unit": unit,
        "price": price,
        "stallId": stall_id,
        "ts": ts,
        "lang": str(body.get("lang") or "")[:10],
        "transcript": str(body.get("transcript") or "")[:500],
    }
    if qty is not None:
        row["qty"] = qty
    src = source_id(event)
    if src:
        row["src"] = src
    table().put_item(Item=row)

    band = recompute_band(market_id, item)
    return response(200, {"band": band, "priceWarning": price_warning(price, unit, band)})


def price_warning(price, unit, band):
    """True if the price is far from the market median (likely a mishearing, e.g. 9 heard as 99).

    Not 'outside low-high': the band is the middle half of prices, so honest prices often sit outside it.
    """
    if not band or band["unit"] != unit or band["n"] < 2:
        return False
    median = Decimal(band["median"])
    return price < median * Decimal("0.5") or price > median * Decimal("1.5")
