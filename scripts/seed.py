"""Seed the demo market so the board and the IQR band work from the first second of the demo (Part 1 step 5).

    python scripts/seed.py            # seed today (IST); safe to run again (skips prices already there)
    python scripts/seed.py --reset    # delete today's seed-stall prices first, then post them again
    python scripts/seed.py --api https://xxxx.execute-api.ap-southeast-2.amazonaws.com

What it does:
1. Writes the market meta row  MARKET#demo / META  (name, lat/lon, 3 highway feeder points) to DynamoDB.
2. Writes 6 stalls x 5 items of PRICE rows straight to DynamoDB, each with its own `src` ("seed-<stall>"),
   then recomputes every BAND#<item> with the same backend/lib/pricing.py the Lambda uses (no band math
   is duplicated here). Not via POST /prices: that tags rows with the caller's hashed IP, and the
   anti-flooding cap counts at most 3 stalls per source, so 6 stalls from one laptop would count as 3.
3. Prints GET /board/demo.

Data is per day (MKT#demo#<yyyy-mm-dd>, IST), so run it again on the demo / recording day.
Uses your own AWS CLI login (aws configure), region ap-southeast-2. No keys in this file.
The API URL is read from the `mandipulse` CloudFormation stack outputs unless --api is given.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

# Reuse the Lambda's own pricing code for the bands.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
os.environ.setdefault("TABLE_NAME", "MandiPulse")
os.environ.setdefault("AWS_DEFAULT_REGION", "ap-southeast-2")
from lib.pricing import recompute_band  # noqa: E402

REGION = "ap-southeast-2"
STACK = "mandipulse"
TABLE = "MandiPulse"
MARKET_ID = "demo"
IST = timezone(timedelta(hours=5, minutes=30))

META = {
    "name": "Thiruparankundram Sunday Sandhai",
    "city": "Madurai",
    "lat": Decimal("9.8806"),
    "lon": Decimal("78.0711"),
    # Points on the highways the wholesale trucks use; the fog engine (Part 2) checks visibility here.
    "feederPoints": [
        {"name": "NH44 Dindigul-Madurai (Vadipatti)", "lat": Decimal("10.0837"), "lon": Decimal("77.9616")},
        {"name": "NH38 Trichy-Madurai (Melur)", "lat": Decimal("10.0318"), "lon": Decimal("78.3389")},
        {"name": "NH44 Virudhunagar-Madurai (Tirumangalam)", "lat": Decimal("9.8222"), "lon": Decimal("77.9843")},
    ],
}

# item -> unit. Greens are sold per bunch, the rest per kg.
ITEMS = {"tomato": "kg", "onion": "kg", "potato": "kg", "spinach": "bunch", "coriander": "bunch"}

# Rupees per unit, one row per stall, in ITEMS order. A realistic spread so the band isn't flat.
STALLS = {
    "stall-01": [28, 42, 34, 15, 10],
    "stall-02": [30, 45, 36, 18, 12],
    "stall-03": [32, 40, 35, 15, 10],
    "stall-04": [26, 44, 38, 20, 12],
    "stall-05": [30, 46, 34, 16, 15],
    "stall-06": [34, 43, 40, 18, 10],
}


def call(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"content-type": "application/json"} if payload is not None else {}
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def api_url_from_stack():
    cfn = boto3.client("cloudformation", region_name=REGION)
    outputs = cfn.describe_stacks(StackName=STACK)["Stacks"][0].get("Outputs", [])
    for o in outputs:
        if o["OutputKey"] == "ApiUrl":
            return o["OutputValue"]
    sys.exit("ApiUrl not found in the stack outputs; pass --api")


def todays_seed_rows(table, day_pk):
    """Today's PRICE rows that belong to the seed stalls (never touches real vendors' rows)."""
    rows, kwargs = [], {
        "KeyConditionExpression": Key("PK").eq(day_pk) & Key("SK").begins_with("PRICE#"),
        "ConsistentRead": True,
    }
    while True:
        page = table.query(**kwargs)
        rows.extend(r for r in page.get("Items", []) if r.get("stallId") in STALLS)
        if "LastEvaluatedKey" not in page:
            return rows
        kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]


def main():
    ap = argparse.ArgumentParser(description="Seed the MandiPulse demo market for today (IST).")
    ap.add_argument("--api", help="API base URL (default: read from the mandipulse stack)")
    ap.add_argument("--reset", action="store_true", help="delete today's seed-stall prices before posting")
    args = ap.parse_args()

    api = (args.api or api_url_from_stack()).rstrip("/")
    table = boto3.resource("dynamodb", region_name=REGION).Table(TABLE)
    today = datetime.now(IST).strftime("%Y-%m-%d")
    day_pk = f"MKT#{MARKET_ID}#{today}"
    print(f"API {api}\nMarket {MARKET_ID}, day {today} (IST)")

    # 1. Market meta (put_item overwrites, so running twice is fine)
    table.put_item(Item={"PK": f"MARKET#{MARKET_ID}", "SK": "META", **META})
    print(f"META written: {META['name']}")

    # 2. Prices. Skip (stall, item) pairs already seeded today, unless --reset.
    existing = todays_seed_rows(table, day_pk)
    if args.reset and existing:
        with table.batch_writer() as batch:
            for r in existing:
                batch.delete_item(Key={"PK": r["PK"], "SK": r["SK"]})
        print(f"--reset: deleted {len(existing)} seed price rows")
        existing = []
    done = {(r["stallId"], r["item"]) for r in existing}

    posted = skipped = 0
    ts = datetime.now(IST).isoformat(timespec="seconds")
    with table.batch_writer() as batch:
        for stall_id, prices in STALLS.items():
            for (item, unit), price in zip(ITEMS.items(), prices):
                if (stall_id, item) in done:
                    skipped += 1
                    continue
                batch.put_item(Item={
                    "PK": day_pk, "SK": f"PRICE#{item}#{ts}#{stall_id}",
                    "item": item, "unit": unit, "price": Decimal(price), "stallId": stall_id, "ts": ts,
                    "lang": "en-IN", "transcript": "seed data", "src": f"seed-{stall_id}",
                })
                posted += 1
    for item in ITEMS:
        recompute_band(MARKET_ID, item)
    print(f"Prices written: {posted}, already there: {skipped}; bands recomputed for {len(ITEMS)} items")

    # 3. Show the board
    status, board = call("GET", f"{api}/board/{MARKET_ID}")
    if status != 200:
        sys.exit(f"GET /board/{MARKET_ID} failed: {status} {board}")
    print(f"\nBoard: {board['market'].get('name')}")
    for it in board["items"]:
        print(f"  {it['item']:<10} Rs {it['low']}-{it['high']}/{it['unit']}  median {it['median']}  n={it['n']}")


if __name__ == "__main__":
    main()
