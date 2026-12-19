"""Demo switch for the fog engine (Part 2). Invokes the refreshFog Lambda directly with your AWS CLI login,
so there is no public URL that could switch fog on.

    py -3.12 scripts/fog_demo.py on                 # dense fog (150 m) for 120 min -> banner + wider upper band
    py -3.12 scripts/fog_demo.py on --vis 600       # moderate fog (x1.07)
    py -3.12 scripts/fog_demo.py on --cold 8        # also the cold-wave hint (8 C)
    py -3.12 scripts/fog_demo.py on --minutes 30
    py -3.12 scripts/fog_demo.py off                # end the simulation, re-check real weather now
    py -3.12 scripts/fog_demo.py check              # same as the 15-min schedule (keeps a running simulation)

Banners say "Simulated fog for demo" while a simulation is on; the video must show that (CONTEXT.md 6.2).
"""
import argparse
import json

import boto3

REGION = "ap-southeast-2"
STACK = "mandipulse"


def function_name():
    cfn = boto3.client("cloudformation", region_name=REGION)
    for o in cfn.describe_stacks(StackName=STACK)["Stacks"][0].get("Outputs", []):
        if o["OutputKey"] == "RefreshFogFunctionName":
            return o["OutputValue"]
    raise SystemExit("RefreshFogFunctionName not in stack outputs; run sam build && sam deploy first")


def main():
    ap = argparse.ArgumentParser(description="Turn simulated fog on/off for the demo market.")
    ap.add_argument("action", choices=["on", "off", "check"])
    ap.add_argument("--market", default="demo")
    ap.add_argument("--vis", type=float, default=150, help="simulated min visibility in metres (default 150)")
    ap.add_argument("--cold", type=float, help="also simulate this temperature in C (below 10 shows the cold hint)")
    ap.add_argument("--minutes", type=int, default=120, help="how long the simulation lasts (default 120)")
    args = ap.parse_args()

    payload = {"marketId": args.market}
    if args.action == "on":
        payload.update({"simulateFog": args.vis, "minutes": args.minutes})
        if args.cold is not None:
            payload["simulateCold"] = args.cold
    elif args.action == "off":
        payload["clear"] = True

    res = boto3.client("lambda", region_name=REGION).invoke(
        FunctionName=function_name(), Payload=json.dumps(payload).encode())
    body = json.loads(res["Payload"].read() or b"null")
    if res.get("FunctionError"):
        raise SystemExit(f"Lambda error: {body}")
    print(json.dumps(body, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
