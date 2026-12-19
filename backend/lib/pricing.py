"""Fair-price band per item (CONTEXT.md section 6.1).

The pure functions (percentile, pick_prices, compute_band) have no AWS calls, so they are easy to test.
recompute_band() reads today's PRICE rows + the fog alert and writes the BAND#<item> row.
"""
from collections import Counter
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from boto3.dynamodb.conditions import Key

from lib.db import IST, day_pk, now_iso, table

WINDOW_MINUTES = 60      # prefer prices from the last hour...
MIN_RECENT = 3           # ...unless fewer than 3 stalls reported in it, then use the whole day
MIN_FOR_IQR = 4          # IQR outlier filter needs at least 4 prices
NARROW_BAND = 0.06       # band narrower than 6% of the median -> use median +/- 5%
MAX_STALLS_PER_SOURCE = 3  # stalls counted per hashed source IP (anti-flooding, see pick_prices)


def percentile(values, p):
    """Linear-interpolation percentile (same as numpy's default). values must not be empty."""
    s = sorted(values)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * p / 100
    lo = int(pos)
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def rupees(x):
    """Round to the nearest Rs 1, halves up (Python's round() would round 2.5 to 2)."""
    return int(Decimal(str(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def pick_prices(entries, now):
    """Choose which PRICE rows count for the band.

    - Only the latest price from each stall counts, so one stall can't flood the band.
    - Last 60 minutes first; if fewer than 3 stalls there, use the whole day.
    - Only one unit per band (the most common one), so per-kg and per-bunch prices never mix.
    Returns (prices, unit).
    """
    newest_first = sorted(entries, key=lambda e: e["ts"], reverse=True)
    latest = {}
    for e in newest_first:
        latest.setdefault(e["stallId"], e)
    day = sorted(latest.values(), key=lambda e: e["ts"], reverse=True)

    # No vendor login yet, so cap how many stalls one source (hashed IP, see submit_price) can add:
    # a script inventing 50 stalls counts as 3. A few real vendors can share a mobile network's IP,
    # so the cap is 3, not 1. Rows without `src` (older rows) are not capped.
    per_src, capped = Counter(), []
    for e in day:
        src = e.get("src")
        if src:
            per_src[src] += 1
            if per_src[src] > MAX_STALLS_PER_SOURCE:
                continue
        capped.append(e)
    day = capped

    cutoff = now - timedelta(minutes=WINDOW_MINUTES)
    recent = [e for e in day if datetime.fromisoformat(e["ts"]) >= cutoff]
    chosen = recent if len(recent) >= MIN_RECENT else day
    if not chosen:
        return [], None

    # Counter keeps first-seen order on ties, and chosen is newest first, so a tie goes to the newest unit.
    unit = Counter(e.get("unit") or "kg" for e in chosen).most_common(1)[0][0]
    prices = [float(e["price"]) for e in chosen if (e.get("unit") or "kg") == unit]
    return prices, unit


def compute_band(prices, multiplier=1.0):
    """IQR-filtered band. Returns {low, high, median, n} in whole rupees, or None if no prices."""
    if not prices:
        return None
    kept = list(prices)
    if len(prices) >= MIN_FOR_IQR:
        q1, q3 = percentile(prices, 25), percentile(prices, 75)
        iqr = q3 - q1
        kept = [p for p in prices if q1 - 1.5 * iqr <= p <= q3 + 1.5 * iqr]

    median = percentile(kept, 50)
    low, high = percentile(kept, 25), percentile(kept, 75)
    if high - low < NARROW_BAND * median:
        low, high = median * 0.95, median * 1.05
    high = high * multiplier          # fog widens only the upper bound

    return {
        "low": rupees(low),
        "high": rupees(high),
        "median": rupees(median),
        "n": len(prices),             # stalls reporting (before outliers are dropped), shown on the board
    }


# ---------- DynamoDB ----------

def load_entries(market_id, item, date=None):
    """Today's PRICE rows for one item. Consistent read, so a price saved just now is included."""
    rows, kwargs = [], {
        "KeyConditionExpression": Key("PK").eq(day_pk(market_id, date)) & Key("SK").begins_with(f"PRICE#{item}#"),
        "ConsistentRead": True,
    }
    while True:
        page = table().query(**kwargs)
        rows.extend(page.get("Items", []))
        if "LastEvaluatedKey" not in page:
            return rows
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def fog_multiplier(market_id, date=None):
    """Multiplier from today's ALERT#FOG row (written by the fog engine in Part 2). 1.0 if none."""
    alert = table().get_item(Key={"PK": day_pk(market_id, date), "SK": "ALERT#FOG"},
                             ConsistentRead=True).get("Item")   # refreshFog recomputes right after writing it
    if not alert or not alert.get("active"):
        return 1.0
    return max(1.0, float(alert.get("multiplier") or 1))


def recompute_band(market_id, item, date=None):
    """Recompute and save BAND#<item> for today. Returns the band dict (or None if no prices)."""
    prices, unit = pick_prices(load_entries(market_id, item, date), datetime.now(IST))
    multiplier = fog_multiplier(market_id, date)
    band = compute_band(prices, multiplier)
    if band is None:
        return None
    band.update({
        "item": item,
        "unit": unit,
        "fogApplied": multiplier > 1.0,
        "updatedAt": now_iso(),
    })
    table().put_item(Item={"PK": day_pk(market_id, date), "SK": f"BAND#{item}",
                           **{k: v for k, v in band.items() if k != "item"}})
    return band
