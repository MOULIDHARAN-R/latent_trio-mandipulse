r"""Draw docs/architecture.svg (Part 3 step 2). Plain boxes and arrows, no third-party icons, no extra libraries.

    py -3.12 scripts/make_architecture.py docs/architecture.svg
    # PNG (2x, 3200x1800) with headless Chrome:
    & "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --hide-scrollbars `
      --force-device-scale-factor=2 --window-size=1600,900 --screenshot="$PWD\docs\architecture.png" "$PWD\docs\architecture.svg"

Draw only what is deployed (check with: aws lambda list-functions --region ap-southeast-2).
"""
import sys

W, H = 1600, 900
out = []
A = out.append

C = {
    "front": "#DD344C", "integ": "#E7157B", "compute": "#ED7100", "storage": "#7AA116",
    "ml": "#01A88D", "db": "#C925D1", "ext": "#5A6B7B", "ink": "#16191F", "muted": "#545B64",
    "line": "#8D99A8",
}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def box(x, y, w, h, title, lines=(), color=C["ext"], fill="#FFFFFF", dashed=False, tsize=17):
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    A(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="#C9D1DA" stroke-width="1.5"{dash}/>')
    A(f'<rect x="{x}" y="{y}" width="6" height="{h}" rx="3" fill="{color}"/>')
    A(f'<text x="{x+18}" y="{y+27}" font-size="{tsize}" font-weight="700" fill="{C["ink"]}">{esc(title)}</text>')
    for i, ln in enumerate(lines):
        A(f'<text x="{x+18}" y="{y+50+i*19}" font-size="13.5" fill="{C["muted"]}">{esc(ln)}</text>')


def arrow(points, label=None, lx=None, ly=None, color=C["line"], dashed=False, anchor="middle"):
    d = "M" + " L".join(f"{x},{y}" for x, y in points)
    dash = ' stroke-dasharray="5 4"' if dashed else ""
    A(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2"{dash} marker-end="url(#ah)"/>')
    if label:
        A(f'<text x="{lx}" y="{ly}" font-size="12.5" fill="{C["muted"]}" text-anchor="{anchor}">{esc(label)}</text>')


A(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
  'font-family="Segoe UI, Helvetica, Arial, sans-serif">')
A('<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
  f'<path d="M0,0 L10,5 L0,10 z" fill="{C["line"]}"/></marker></defs>')
A(f'<rect width="{W}" height="{H}" fill="#F7F8FA"/>')

# Title
A(f'<text x="40" y="48" font-size="28" font-weight="800" fill="{C["ink"]}">MandiPulse architecture</text>')
A(f'<text x="40" y="74" font-size="15" fill="{C["muted"]}">Voice-first, fog-aware fair-price board for weekly markets · '
  'everything deployed with AWS SAM (template.yaml) · Team Latent Squad, AWS Winter Hacks 2026</text>')

# AWS region boundary
A('<rect x="285" y="100" width="1025" height="680" rx="14" fill="#FFFFFF" fill-opacity="0.55" '
  'stroke="#232F3E" stroke-width="1.5" stroke-dasharray="8 6"/>')
A(f'<text x="300" y="766" font-size="14" font-weight="700" fill="#232F3E">AWS Cloud · region ap-southeast-2 (Sydney)</text>')

# Users
box(40, 150, 200, 112, "Vendor phone", ["Speak price (ta/hi/te/en)", "Crate / packet photos", "Flash clear at 4 PM"], C["ext"])
box(40, 330, 200, 112, "Shopper phone", ["Scan QR → live board", "Auto-refresh every 20 s", "Sign up for deals"], C["ext"])


# Front door
box(300, 150, 230, 96, "AWS Amplify Hosting", ["Static HTML / CSS / JS", "vendor · board · landing"], C["front"])
box(300, 290, 230, 128, "Amazon API Gateway", ["HTTP API, CORS", "Throttled: burst 20, 10 req/s", "Daily caps on paid routes"], C["integ"])
box(300, 600, 230, 118, "Amazon EventBridge", ["Scheduler", "16:00 IST daily", "every 15 min"], C["integ"])

# Lambda group
LX, LY, LW = 600, 150, 400
A(f'<rect x="{LX}" y="{LY}" width="{LW}" height="590" rx="12" fill="#FFF7EF" stroke="{C["compute"]}" stroke-width="1.5"/>')
A(f'<text x="{LX+18}" y="{LY+28}" font-size="17" font-weight="700" fill="{C["ink"]}">AWS Lambda · Python 3.12</text>')
fns = [
    ("POST /upload-url", "getUploadUrl", "presigned S3 PUT"),
    ("POST /voice", "startVoice", "Transcribe batch job"),
    ("GET /voice/{jobId}", "getVoice", "transcript → Bedrock JSON"),
    ("POST /prices", "submitPrice", "IQR fair-price band"),
    ("GET /board/{id}", "getBoard", "bands, badges, fog, deals"),
    ("POST /inspect", "inspect", "Bedrock vision badge"),
    ("POST /clearance", "clearance", "flash crate → SNS"),
    ("POST /subscribe", "subscribe", "SNS email + filter"),
]
rows = {}
y = LY + 44
for route, name, what in fns:
    A(f'<rect x="{LX+14}" y="{y}" width="{LW-28}" height="42" rx="7" fill="#FFFFFF" stroke="#F3C9A0"/>')
    A(f'<text x="{LX+28}" y="{y+18}" font-size="14" font-weight="700" fill="{C["ink"]}">{esc(name)}</text>')
    A(f'<text x="{LX+28}" y="{y+35}" font-size="12" fill="{C["muted"]}" font-family="Consolas, monospace">{esc(route)}</text>')
    A(f'<text x="{LX+LW-26}" y="{y+27}" font-size="12.5" fill="{C["muted"]}" text-anchor="end">{esc(what)}</text>')
    rows[name] = y + 21
    y += 48
A(f'<text x="{LX+18}" y="{y+16}" font-size="12.5" font-weight="700" fill="{C["compute"]}">SCHEDULED · no public route</text>')
y += 26
for name, what in [("startClearance", "CLEARANCE mode → SNS"), ("refreshFog", "Open-Meteo visibility → fog alert")]:
    A(f'<rect x="{LX+14}" y="{y}" width="{LW-28}" height="42" rx="7" fill="#FFFFFF" stroke="#F3C9A0"/>')
    A(f'<text x="{LX+28}" y="{y+26}" font-size="14" font-weight="700" fill="{C["ink"]}">{name}</text>')
    A(f'<text x="{LX+LW-26}" y="{y+26}" font-size="12.5" fill="{C["muted"]}" text-anchor="end">{esc(what)}</text>')
    rows[name] = y + 21
    y += 48

# Services
SX, SW = 1060, 225
box(SX, 150, SW, 92, "Amazon S3", ["audio/ · images/ · transcripts/", "7-day expiry"], C["storage"])
box(SX, 262, SW, 92, "Amazon Transcribe", ["Batch: ta-IN, hi-IN,", "te-IN, en-IN"], C["ml"])
box(SX, 374, SW, 100, "Amazon Bedrock", ["Claude Haiku 4.5", "speech text → price JSON", "photo → freshness / expiry"], C["ml"])
box(SX, 486, SW, 100, "Amazon DynamoDB", ["Table MandiPulse (on-demand)", "prices, bands, badges, fog,", "mode, crates · all Lambdas"], C["db"])
box(SX, 600, SW, 100, "Amazon SNS", ["ClearanceTopic (email)", "filter policy on marketId"], C["integ"])

# Outside: Open-Meteo
box(1360, 700, 200, 92, "Open-Meteo API", ["Free, no key: visibility +", "temperature on 3 highways"], C["ext"], dashed=True)

# --- arrows ---
arrow([(240, 190), (300, 190)], "pages", 262, 182)
arrow([(240, 370), (300, 370)], "JSON", 262, 362)
arrow([(240, 225), (262, 225), (262, 330), (300, 330)])
arrow([(530, 354), (600, 354)], "invoke", 565, 346)
# Vendor phone -> S3 presigned PUT (over the top)
arrow([(140, 150), (140, 118), (1172, 118), (1172, 150)], "audio / photo upload: presigned S3 PUT", 820, 112)
# Lambdas -> services
RX = LX + LW
arrow([(RX, rows["getUploadUrl"]), (SX, rows["getUploadUrl"])])
arrow([(RX, rows["startVoice"]), (1030, rows["startVoice"]), (1030, 300), (SX, 300)])
arrow([(RX, rows["getVoice"]), (1040, rows["getVoice"]), (1040, 412), (SX, 412)])
arrow([(RX, rows["inspect"]), (1040, rows["inspect"]), (1040, 440), (SX, 440)])
arrow([(RX, rows["getBoard"]), (1020, rows["getBoard"]), (1020, 536), (SX, 536)])
arrow([(RX, rows["subscribe"]), (1030, rows["subscribe"]), (1030, 612), (SX, 612)])
arrow([(RX, rows["startClearance"]), (SX, rows["startClearance"])])
arrow([(RX, rows["refreshFog"]), (1012, rows["refreshFog"]), (1012, 760), (1360, 760)], "HTTPS", 1335, 752)
# Transcribe writes transcript to S3
arrow([(1172, 262), (1172, 242)])
# EventBridge -> scheduled lambdas
arrow([(530, 640), (565, 640), (565, rows["startClearance"]), (600, rows["startClearance"])])
arrow([(530, 690), (565, 690), (565, rows["refreshFog"]), (600, rows["refreshFog"])])
# SNS -> inbox
box(1360, 590, 200, 92, "Shopper inbox", ["Clearance + flash-deal", "emails (after Confirm)"], C["ext"])
arrow([(SX + SW, 636), (1360, 636)], "email", 1336, 628)

# Footer strip
A(f'<text x="40" y="880" font-size="13.5" fill="{C["muted"]}">'
  'Infrastructure as code: AWS SAM · Logs: Amazon CloudWatch Logs (every Lambda) · Lambdas use IAM roles, no keys in code · '
  'Region ap-southeast-2 · Open-Meteo is the only service outside AWS</text>')
A("</svg>")

open(sys.argv[1], "w", encoding="utf-8").write("\n".join(out))
print("wrote", sys.argv[1])
