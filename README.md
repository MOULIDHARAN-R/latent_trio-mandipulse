# MandiPulse

**Voice-first, fog-aware fair-price board for India's weekly markets.**
A vendor speaks a price in their own language; it turns into a live fair-price board that shoppers open by
scanning a QR code at the market gate, with AI freshness and expiry badges and an evening clearance alert so
less food gets thrown away.

Built by **Team Latent Squad** for **AWS Winter Hacks 2026** (WeMakeDevs × AWS Builder Center).

| | |
| --- | --- |
| **Live app** | https://main.ddxuc9nlh3jja.amplifyapp.com |
| **Live price board** (demo market) | https://main.ddxuc9nlh3jja.amplifyapp.com/board.html?market=demo |
| **Vendor page** | https://main.ddxuc9nlh3jja.amplifyapp.com/vendor.html |
| **Region** | AWS `ap-southeast-2` (Sydney) |

<p align="center">
  <img src="frontend/assets/qr-demo.png" width="180" alt="QR code that opens the live price board for the demo market"><br>
  <em>Scan to open the live board for the demo market (Thiruparankundram Sunday Sandhai, Madurai).</em>
</p>

<!-- Screenshots: add phone screenshots of vendor.html (confirm card), board.html (fog banner + badges)
     and the clearance email here, e.g. docs/screenshots/*.png -->

---

## The winter problem

Weekly markets (*sandhai* / *haat*) in Tamil Nadu and across India run on cash, trust and word of mouth.
Winter makes three things worse:

1. **Morning:** dense fog on the highways delays the wholesale trucks, so early produce is scarce, but vendors
   don't know and price at yesterday's rates.
2. **Afternoon:** the delayed trucks arrive together, supply floods in, prices crash, and produce wilts in the
   cold and dew.
3. **Trust:** shoppers can't check fair prices, freshness or expiry dates at an informal market.

**Personas:** *Selvi*, a vegetable vendor at a Sunday sandhai near Madurai who speaks Tamil and can't type with
one hand while weighing; *Arjun*, a shopper and hostel mess manager who wants a fair price and fresh stock, and
buys in bulk in the evening.

## How MandiPulse solves it

MandiPulse gives everyone at the market the same live information, using only a phone and a web link.
No app to install, no login, no typing.

**1. Vendors can share prices just by speaking.**
Selvi taps one big button and says the price in Tamil, the way she would say it to a customer:
*"thakkali kilo muppadhu rooba"* (tomato, ₹30 a kilo). MandiPulse turns her voice into the item and price, shows
it back to her to check, and puts it on the market's live board. It also works in Hindi, Telugu and English.

**2. Everyone sees a fair price, not one person's guess.**
The board combines the latest price from every stall into a **fair range** for each item (for example
*tomato ₹29–32 per kg, 8 stalls*). Very high or very low prices are left out, so one wrong or greedy price can't
change the range. Arjun scans the QR code at the market gate and knows what is fair before he starts buying.
If a vendor's own price is far from the market, the app asks them to double-check it.

**3. Fog delays are seen before they surprise anyone (morning problem).**
Every 15 minutes MandiPulse checks the weather on the highways that bring trucks to the market. When there is
thick fog, the board shows a warning like *"Dense fog on NH44: trucks likely delayed"* and lets the top of the
fair range go up a little. Vendors know early stock is scarce, and shoppers understand why prices are higher
that morning. When the fog clears, the range goes back to normal by itself.

**4. Leftover produce gets sold instead of thrown away (afternoon problem).**
At 4 PM the market switches to **evening clearance**. Vendors post their leftover stock at 20% or 30% off in a
few taps. The deal appears on the board straight away, and shoppers who signed up get an **email**, so bulk
buyers like Arjun come for it. Vendors earn something instead of nothing, and less food is wasted.

**5. Shoppers can trust what they buy.**
A vendor can take a photo of a crate, and AI gives a freshness grade (A, B or C) that shoppers see on the board.
For packets, the AI reads the printed expiry date; items close to expiry are marked, and **expired items are
marked "Do not sell" and can't be put on clearance.** If the date is unclear, nothing is shown rather than a
wrong date. Every badge says it is an AI-assisted visual check, not a lab test.

| Problem | What MandiPulse does |
| --- | --- |
| Vendors can't type while working, and many prefer their own language | Speak the price in Tamil, Hindi, Telugu or English |
| Shoppers can't tell what a fair price is | Live fair range from all stalls, opened with a QR code |
| Morning fog delays trucks and nobody knows | Highway fog check every 15 minutes, with a warning on the board |
| Afternoon glut, unsold produce goes to waste | 4 PM clearance deals on the board + email alerts |
| No way to check freshness or expiry | Photo-based freshness and expiry badges; expired stock blocked |

## What it does (feature details)

| Feature | How it works |
| --- | --- |
| 🎙️ **Voice price entry** | The vendor picks a language once (Tamil, Hindi, Telugu or English), taps the mic and says e.g. *"thakkali kilo muppadhu rooba"*. Amazon Transcribe turns it into text; Amazon Bedrock (Claude Haiku 4.5) extracts `{item, qty, unit, price}`. The vendor always sees an editable **confirm card** before anything is published. A typed form is the fallback. |
| ⚖️ **Fair-price band** | For each item the board shows the middle half (IQR) of the latest price from each stall, after dropping outliers, plus how many stalls reported. A price far from the median gets a *"Check this price?"* warning (Transcribe once heard 9 as 99). |
| 🌫️ **Fog-aware pricing alert** | Every 15 minutes, EventBridge Scheduler runs a Lambda that reads Open-Meteo visibility on the 3 feeder highways. Below 1 km the board shows a fog banner and widens only the **upper** bound (×1.07 moderate, ×1.15 dense). This is a **transparent heuristic, not a prediction model.** A cold-wave hint appears below 10 °C. |
| 🥬 **Freshness badge** | A crate photo goes to Bedrock vision, which returns grade A/B/C, a short label and "best within N hours". If the photo looks like a different item than the vendor typed, the page asks which it is. |
| 📦 **Expiry check** | A packet label photo goes to Bedrock vision, which reads the MFG/EXP dates. **The Lambda, not the model, decides** *near expiry* (0-2 days left) and *expired* ("Do not sell"). Dates read with low confidence are not published. |
| ⚡ **4 PM flash clearance + email** | At 16:00 IST, EventBridge switches the market to clearance mode and Amazon SNS emails subscribed shoppers. Vendors get a *Flash clear* card (20% / 30% off, price prefilled from today's median). Each deal shows on the board and is emailed. **Expired items are refused.** |

Every AI badge carries the note *"AI-assisted visual check, not a lab test."*

---

## System architecture

![MandiPulse architecture](docs/architecture.png)

Everything runs **serverless in one AWS region** (`ap-southeast-2`) and is defined in one AWS SAM template
(`template.yaml`). There are no servers to manage, no containers, and no AWS keys in the code: every Lambda uses
its own least-privilege IAM role.

### Components

| Layer | AWS service | What it does in MandiPulse |
| --- | --- | --- |
| Hosting | **AWS Amplify Hosting** | Serves the static site (`frontend/`: plain HTML, CSS and JavaScript, no framework, light enough for slow 3G). |
| API | **Amazon API Gateway** (HTTP API) | Public JSON API with CORS. Every route is throttled (burst 20, 10 requests/s). |
| Compute | **AWS Lambda** (Python 3.12, boto3) | 10 small functions, one per job (table below). |
| Storage | **Amazon S3** | Voice clips (`audio/`), photos (`images/`), transcripts and cached model replies. Uploads go straight from the phone with a 5-minute presigned PUT URL. Files expire after 7 days. |
| Speech to text | **Amazon Transcribe** | Batch jobs in `ta-IN`, `hi-IN`, `te-IN`, `en-IN` (Tamil and Telugu are batch-only, so one code path for all). |
| AI | **Amazon Bedrock** (Claude Haiku 4.5) | Text: transcript → price JSON. Vision: crate photo → freshness grade; label photo → MFG/EXP dates. Called with the Converse API, temperature 0, capped output. |
| Database | **Amazon DynamoDB** | One on-demand table, `MandiPulse` (single-table design, below). |
| Scheduling | **Amazon EventBridge Scheduler** | `rate(15 minutes)` → `refreshFog`; `cron(0 16 * * ? *)` in `Asia/Kolkata` → `startClearance`. |
| Notifications | **Amazon SNS** | One email topic; every message carries a `marketId` attribute and each subscription has a filter policy, so shoppers get only their market's deals. |
| Observability | **Amazon CloudWatch Logs** | Logs from every Lambda. |
| Infrastructure as code | **AWS SAM** | `template.yaml` defines the table, bucket, API, functions, IAM policies, schedules and topic. `sam build && sam deploy` ships it. |
| External | Open-Meteo API | Free, no key: hourly visibility and temperature for the feeder highways. |

### Lambda functions

| Function | Trigger | Job |
| --- | --- | --- |
| `getUploadUrl` | `POST /upload-url` | Presigned S3 PUT for a voice clip or photo. |
| `startVoice` | `POST /voice` | Checks the clip size (max 300 KB, about 15 s), starts a Transcribe batch job. |
| `getVoice` | `GET /voice/{jobId}` | Reads the transcript, asks Bedrock for `{item, qty, unit, price}`, caches the result. |
| `submitPrice` | `POST /prices` | Saves a confirmed price and recomputes that item's fair-price band. |
| `getBoard` | `GET /board/{marketId}` | Today's bands, badges, fog alert, mode and clearance deals in one call. |
| `inspect` | `POST /inspect` | Photo → Bedrock vision → freshness or expiry badge. |
| `clearance` | `POST /clearance` | Lists a flash-clear deal (clearance mode only, never expired items) and emails subscribers. |
| `subscribe` | `POST /subscribe` | SNS email subscription with a `marketId` filter policy. |
| `refreshFog` | EventBridge, every 15 min | Open-Meteo → fog alert → widens or restores the bands. |
| `startClearance` | EventBridge, 16:00 IST | Switches the market to clearance mode and emails subscribers. |

The two scheduled functions have **no public URL**. The demo switches (`scripts/fog_demo.py`,
`scripts/clearance_demo.py`) invoke them directly with the team's own AWS login, so nobody on the internet can
put fake fog or a fake clearance on the live board.

### How a price gets to the board

1. The vendor taps the mic. The browser records WebM (Android) or MP4 (iPhone) audio.
2. `POST /upload-url` returns a presigned URL, and the phone uploads the clip straight to S3.
3. `POST /voice` starts a Transcribe batch job. The page polls `GET /voice/{jobId}` (about 10-20 s).
4. `getVoice` sends the transcript (e.g. `தக்காளி கிலோ ₹30.`) to Bedrock and gets back `tomato, kg, ₹30`.
5. The vendor checks the **confirm card** and taps Save. `POST /prices` stores the price and recomputes the band.
6. Shoppers' boards refresh every 20 seconds and show the new range.

### Data model (DynamoDB single table)

Partition key = one market on one IST day, so a day's whole board is a single query and every day starts fresh.

| Entity | PK | SK |
| --- | --- | --- |
| Market info + feeder highways | `MARKET#<marketId>` | `META` |
| Price entry | `MKT#<marketId>#<date>` | `PRICE#<item>#<timestamp>#<stallId>` |
| Fair-price band | `MKT#<marketId>#<date>` | `BAND#<item>` |
| Freshness / expiry badge | `MKT#<marketId>#<date>` | `BADGE#<stallId>#<item>` |
| Fog alert | `MKT#<marketId>#<date>` | `ALERT#FOG` |
| Market mode (`NORMAL` / `CLEARANCE`) | `MKT#<marketId>#<date>` | `MODE` |
| Flash-clear deal | `MKT#<marketId>#<date>` | `CLEAR#<stallId>#<item>` |
| Email subscriber | `MARKET#<marketId>` | `SUB#<email>` |
| Daily usage counter | `QUOTA#<date>` | `voice` / `inspect` / `clearance` / `subscribe` |

### Keeping a public, login-free demo safe and cheap

The API has no login, so we protected the parts that cost money or send email:

- **Throttling** on every route (burst 20, 10 req/s).
- **Daily caps** with an atomic DynamoDB counter: 150 voice jobs, 100 photo checks, 50 clearance posts and
  20 email sign-ups a day, then a friendly `429`.
- **Audio size check** before Transcribe runs (it bills per minute).
- **Anti-flooding:** each price stores a one-way hash of the caller's IP (never the IP itself), and at most
  3 stalls per source count towards a band.
- **No public switch** for the fog or clearance demos (see above).
- A **$20/month hard spend limit** on the AWS account.

---

## API

| Method | Path | Body | Returns |
| --- | --- | --- | --- |
| POST | `/upload-url` | `{kind: "audio"\|"image", contentType}` | `{url, key}` |
| POST | `/voice` | `{marketId, stallId, lang, audioKey}` | `{jobId}` |
| GET | `/voice/{jobId}` | | `{status, transcript?, extracted?}` |
| POST | `/prices` | `{marketId, stallId, item, qty, unit, price, lang, transcript}` | `{band, priceWarning}` |
| GET | `/board/{marketId}` | | `{market, mode, fog, items, badges, clearance, updatedAt}` |
| POST | `/inspect` | `{marketId, stallId, item, imageKey, mode: "produce"\|"packaged"}` | `{badge}` (409 if the photo looks like another item) |
| POST | `/clearance` | `{marketId, stallId, item, qty, unit, price, discountPct}` | `{ok, crate, notified}` |
| POST | `/subscribe` | `{marketId, email}` | `{ok}` |

---

## Repository layout

```
├── template.yaml            # AWS SAM: table, bucket, HTTP API, 10 Lambdas, schedules, SNS topic, IAM
├── backend/
│   ├── handlers/            # one file per Lambda
│   └── lib/                 # pricing (IQR band), fog, prompts, bedrock, quota, notify, db helpers
├── frontend/                # index.html, vendor.html, board.html, css/, js/, assets/ (Amplify)
├── scripts/                 # deploy, seed data, demo switches, offline tests, diagram + QR generators
├── docs/architecture.png    # diagram above (source: docs/architecture.svg)
└── CONTEXT.md               # full design notes, decisions and build log
```

## Run it yourself

Needs Python 3.12, the AWS CLI (logged in with `aws configure`) and the AWS SAM CLI. Region `ap-southeast-2`.
Your Bedrock account needs access to Claude Haiku 4.5 (or set the `TextModelId` / `VisionModelId`
parameters to another model, e.g. `amazon.nova-lite-v1:0`).

```powershell
sam build
sam deploy --guided                      # first time; later just: sam build && sam deploy
py -3.12 -m pip install --user boto3
py -3.12 scripts/seed.py                 # demo market + 6 stalls x 5 items for today (IST)
py -3.12 scripts/deploy_frontend.py      # zip-deploys frontend/ to Amplify Hosting
```

Set the API URL from the stack outputs in `frontend/js/config.js` before deploying the frontend.

**Demo switches** (use your own AWS login, no public URL):

```powershell
py -3.12 scripts/fog_demo.py on          # simulated dense fog (labelled "Simulated fog for demo")
py -3.12 scripts/fog_demo.py off
py -3.12 scripts/clearance_demo.py on    # evening clearance now + email subscribers
py -3.12 scripts/clearance_demo.py off
```

**Offline tests** (no AWS account needed; AWS calls are faked):

```powershell
py -3.12 scripts/test_voice.py; py -3.12 scripts/test_pricing.py; py -3.12 scripts/test_fog.py
py -3.12 scripts/test_inspect.py; py -3.12 scripts/test_clearance.py
```

## Honest limits

- **Simulated fog in the demo.** Real winter fog on the demo day can't be booked, so the video uses the labelled
  demo switch. The 15-minute live check against real Open-Meteo data runs all the time.
- **The fog multiplier is a heuristic**, not a trained prediction model.
- **No vendor login yet.** Stalls are identified by a name saved on the phone; the safeguards above limit abuse.
- **Badges are AI-assisted visual checks, not lab tests.** Low-confidence expiry dates are held back.
- **Tested phones:** Android Chrome (Tamil and Hindi voice). iPhone Safari and Telugu are not tested yet.
- SMS alerts and geofencing were cut: SNS has no geofencing, and SMS to India needs DLT registration.

## AI coding tools used

- **Claude (Anthropic), through Claude Code and claude.ai**: planning, writing and reviewing the Lambda,
  frontend and test code, the architecture diagram script and this README. Every change was run, tested and
  deployed by the team.

## Team

**Team Latent Squad**

## Credits

- **Public Sans** variable typeface (`frontend/assets/fonts/public-sans/`, SIL Open Font License 1.1).
- **Lucide Icons** (`frontend/js/icons.js`, ISC License, via `@iconify-json/lucide`).
- **Open-Meteo** weather API for highway visibility and temperature forecasts (no API key; data CC BY 4.0).
- **segno** (BSD 3-Clause) generated the QR code (`scripts/make_qr.py`, run locally).
- Architecture diagram drawn by our own script (`scripts/make_architecture.py`); no third-party icon set.
