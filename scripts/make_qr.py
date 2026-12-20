"""Make the market-gate QR code for the live board (CONTEXT.md section 7, Part 3 step 3).

    py -3.12 -m pip install --user segno      # once (pure Python, BSD-3-Clause)
    py -3.12 scripts/make_qr.py               # -> frontend/assets/qr-demo.png and qr-demo.svg
    py -3.12 scripts/make_qr.py --market other-market

Runs locally: no web QR service sees our URL. Error correction "Q" (25%) so a printed, slightly dirty or
creased code at a market gate still scans.
"""
import argparse
import os

import segno

BOARD = "https://main.ddxuc9nlh3jja.amplifyapp.com/board.html"
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "assets")


def main():
    ap = argparse.ArgumentParser(description="Generate the QR code that opens a market's live board.")
    ap.add_argument("--market", default="demo")
    args = ap.parse_args()

    url = f"{BOARD}?market={args.market}"
    qr = segno.make(url, error="q", micro=False)
    name = "qr-demo" if args.market == "demo" else f"qr-{args.market}"
    png = os.path.join(ASSETS, name + ".png")
    svg = os.path.join(ASSETS, name + ".svg")
    qr.save(png, scale=16, border=4, dark="#16191F", light="#FFFFFF")
    qr.save(svg, scale=8, border=4, dark="#16191F", light="#FFFFFF", xmldecl=False, svgclass=None, lineclass=None)
    print(f"{url}\n  version {qr.version}, error {qr.error}\n  -> {os.path.normpath(png)}\n  -> {os.path.normpath(svg)}")


if __name__ == "__main__":
    main()
