"""Demo switch for evening clearance (Part 3 step 1). Invokes the startClearance Lambda directly with your
AWS CLI login, so there is no public URL that could switch clearance on.

    py -3.12 scripts/clearance_demo.py on               # CLEARANCE now + email confirmed subscribers
    py -3.12 scripts/clearance_demo.py on --no-email    # CLEARANCE now, no email
    py -3.12 scripts/clearance_demo.py off              # back to NORMAL, removes today's flash crates

The real switch is the 4:00 PM IST EventBridge schedule. Subscribers are emailed only once a day, when the
market first switches to CLEARANCE (so `off` then `on` again does email again).
"""
import argparse
import json

import boto3

REGION = "ap-southeast-2"
STACK = "mandipulse"


def function_name():
    cfn = boto3.client("cloudformation", region_name=REGION)
    for o in cfn.describe_stacks(StackName=STACK)["Stacks"][0].get("Outputs", []):
        if o["OutputKey"] == "StartClearanceFunctionName":
            return o["OutputValue"]
    raise SystemExit("StartClearanceFunctionName not in stack outputs; run sam build && sam deploy first")


def main():
    ap = argparse.ArgumentParser(description="Turn evening clearance on/off for the demo market.")
    ap.add_argument("action", choices=["on", "off"])
    ap.add_argument("--market", default="demo")
    ap.add_argument("--no-email", action="store_true", help="switch on without emailing subscribers")
    args = ap.parse_args()

    payload = {"marketId": args.market, "mode": "CLEARANCE" if args.action == "on" else "NORMAL"}
    if args.no_email:
        payload["notify"] = False

    res = boto3.client("lambda", region_name=REGION).invoke(
        FunctionName=function_name(), Payload=json.dumps(payload).encode())
    body = json.loads(res["Payload"].read() or b"null")
    if res.get("FunctionError"):
        raise SystemExit(f"Lambda error: {body}")
    print(json.dumps(body, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
