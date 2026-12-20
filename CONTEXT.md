# MandiPulse — Project Context

> Context file for the team and any AI coding assistant working on this repo.
> Read this fully before writing code. If something here conflicts with a later
> decision, update this file first.
>
> **Start here (any new chat or Claude Code session):**
>
> 1. Ask who you're helping: Member A (owner), B or C. All three use the same Claude account and this project, so the person will say "I'm Member B" (or A / C) at the start of a chat.
> 2. If B or C isn't set up yet (no `aws configure`, repo not cloned): guide them through **section 12.3**.
> 3. Otherwise read the **Status log** and **"Next for Member A"** at the end, and section 9, to find the current step. We work **one step at a time, one person at a time**; each member commits and pushes their own step after `git pull`.
> 4. Never ask for or accept access keys or secrets in chat.

## Step owner and status (update before every push)

> **Rule:** before you push, update **your row** here (status + date) and add a line to the **Status log** at the end. Then tell the next owner in the group. One step at a time: only start your step when the row before it says **done + pushed**.
> Owners for steps 3 onward are a suggested rotation; change them if the team agrees.

| Part  | Step | What                                                                                | Owner               | Status                                                                                               |
| ----- | ---- | ----------------------------------------------------------------------------------- | ------------------- | ---------------------------------------------------------------------------------------------------- |
| Setup | 0    | AWS account, IAM users, budget, repo, Bedrock/Transcribe/Open-Meteo tests           | A                   | done + pushed (Dec 18)                                                                               |
| 1     | 1    | Repo + `.gitignore` + CONTEXT.md committed                                          | A                   | done + pushed (Dec 18)                                                                               |
| 1     | 2    | SAM skeleton: table, bucket, HTTP API, `getBoard` (`template.yaml`)                 | A                   | done + pushed (Dec 18)                                                                               |
| 1     | 3    | `/upload-url`, `/voice`, `/voice/{jobId}` (Transcribe batch + Bedrock extraction)   | B                   | done + pushed (Dec 19)                                                                               |
| 1     | 4    | `/prices` + `pricing.py` (IQR band) + full `/board/{marketId}`                      | C                   | done + pushed (Dec 19)                                                                               |
| 1     | 5    | `scripts/seed.py` demo market data                                                  | A                   | done + pushed (Dec 19)                                                                               |
| 1     | 6    | `vendor.html` (mic → confirm → save) + `board.html` (auto-refresh)                  | A (took over from B) | done + pushed (Dec 19)                                                                               |
| 1     | 7    | Amplify deploy + phone test in Tamil and Hindi (Part 1 checkpoint)                  | C                   | done + pushed (Dec 19)                                                                               |
| 2     | 1-2  | Fog engine + `refreshFog` + 15-min schedule + demo override; cold-wave hint         | A                   | done + pushed (Dec 19)                                                                               |
| 2     | 3-4  | `/inspect` produce (freshness) + packaged (expiry) + vendor photo buttons           | C                   | done + pushed (Dec 19); near-expiry packet photo still to test                                       |
| 2     | 5    | UI polish pass (outsider tests the vendor page, fix what confuses them)             | B                   | todo                                                                                                 |
| 2     | 6    | Feature freeze 11 PM Sat                                                            | all                 | todo                                                                                                 |
| 3     | 1    | Clearance + SNS email (`/clearance`, `/subscribe`, 4 PM schedule) — see "Next: Part 3" at the end | A (decided Dec 20) | done + pushed (Dec 20)                                                                               |
| 3     | 2    | Architecture diagram `docs/architecture.png`                                         | A                   | done + pushed (Dec 20)                                                                               |
| 3     | 3-5  | README, QR code, video, writeup, submission (8 PM target, midnight cutoff)           | A (README + QR); video/writeup assign | in progress (A, Dec 20): README + QR done, not pushed; video, writeup, submission todo |

Status values: `todo` · `in progress (name, time)` · `done + pushed (date)`.

---

## 0. Hackathon facts (do not break these)

- **Team:** Latent Squad
- **Event:** AWS Winter Hacks (WeMakeDevs × AWS Builder Center), Dec 17–20, 2026.
- **Deadline:** midnight IST, Sun Dec 20. **Our internal deadline is 8:00 PM Dec 20.**
- **Theme:** winter / festive season. Our winter angle is **fog + cold-wave supply shocks and spoilage at weekly markets**.
- **What gets submitted (one per team):**
  1. Public GitHub repo
  2. Demo video **≤ 3 min** on YouTube (public or unlisted, test in incognito)
  3. Short writeup: problem → what we built → **where AWS fits** → AI coding tools we used
- **Judging:** Idea & impact · Built on AWS · Design & usability · Execution · Demo video.
  "One feature that runs beats five that almost do."
- **Judges only see the video + repo + writeup.** If a feature or AWS service is not _shown in the video_, it doesn't count.
- **Originality:** all code written after Dec 17, 8 AM. Commit often. Credit every third-party asset/library.
- **Never commit AWS keys.** Use `.gitignore`, env vars, IAM roles.

---

## 1. One-line pitch

**MandiPulse lets a weekly-market vendor speak a price in their own language and turns it into a live, fog-aware fair-price board that shoppers open by scanning a QR code at the market gate, with AI freshness and expiry badges and an evening clearance alert so less food gets thrown away.**

### Personas (use them in the video)

- **Selvi**, a vegetable vendor at a Sunday sandhai near Madurai. She can't type with one hand while weighing, and she speaks Tamil.
- **Arjun**, a shopper and hostel mess manager, who wants a fair price and fresh stock and buys in bulk in the evening.

### The winter problem (keep it to these 3 points)

1. **Morning:** fog delays wholesale trucks, so early produce is scarce, but vendors don't know and price at yesterday's rates.
2. **Afternoon:** the delayed trucks arrive together, supply floods in, prices crash, and produce wilts in the cold and dew.
3. **Trust:** shoppers can't verify fair prices, freshness or expiry dates at informal markets.

> ⚠️ Don't use made-up statistics (like "10–18% revenue loss") as facts. Either cite a real source or call them "our estimate".

---

## 2. Scope: what we build vs. what we skip

| Priority        | Feature                                                                                                      | Status       |
| --------------- | ------------------------------------------------------------------------------------------------------------ | ------------ |
| **P0 (must)**   | Voice price entry (Transcribe → Bedrock extraction → confirm card)                                           | Part 1       |
| **P0**          | Fair-price band per item (IQR outlier filter)                                                                | Part 1       |
| **P0**          | Public QR price board (auto-refresh)                                                                         | Part 1       |
| **P0**          | Fog-aware pricing alert (Open-Meteo visibility → multiplier + banner)                                        | Part 2       |
| **P1 (should)** | Freshness badge (photo → Bedrock vision)                                                                     | Part 2       |
| **P1**          | Packaged-goods expiry check (label photo → Bedrock vision reads MFG/EXP)                                     | Part 2       |
| **P2 (nice)**   | 4 PM Flash Clearance (EventBridge → board banner + SNS email)                                                | Part 3       |
| ❌ Cut          | Rekognition (no built-in produce-freshness grading; Custom Labels needs training)                            | —            |
| ❌ Cut          | Geo-fenced 3 km SMS (SNS has no geofencing; SMS to India needs DLT registration)                             | —            |
| ❌ Cut          | Auto language detection (the vendor picks a language once; more reliable)                                    | —            |
| Optional        | Textract for expiry OCR (Textract doesn't read Indian scripts; Bedrock vision handles both jobs in one call) | Only if time |

**Rule:** after each part, the app must be demo-able and deployed. Never break `main`.

---

## 3. Architecture

```
 Vendor phone (Amplify web app)                    Shopper phone (QR → board page)
        │  record audio / photo                               │  GET every 20s
        ▼                                                     ▼
  API Gateway (HTTP API) ──────────────────────────────► Lambda: getBoard
        │
        ├─► Lambda: getUploadUrl ──► S3 (audio/, images/)  [presigned PUT]
        ├─► Lambda: startVoice ───► Amazon Transcribe (batch job, ta-IN / hi-IN / te-IN / en-IN)
        ├─► Lambda: getVoice ─────► reads transcript ─► Amazon Bedrock (text) → {item, qty, unit, price}
        ├─► Lambda: submitPrice ──► DynamoDB (PRICE row) ─► recompute BAND (IQR + fog multiplier)
        ├─► Lambda: inspect ──────► Amazon Bedrock (vision) → freshness / expiry badge
        └─► Lambda: clearance ────► DynamoDB + SNS

  EventBridge Scheduler
        ├─ every 15 min ─► Lambda: refreshFog ─► Open-Meteo API (visibility on feeder routes) ─► DynamoDB ALERT
        └─ 16:00 IST ────► Lambda: startClearance ─► sets CLEARANCE mode + SNS notify subscribers
```

**AWS services (all of them should appear in the video):**
Amplify Hosting · API Gateway · Lambda (Python 3.12, boto3) · S3 · DynamoDB · Transcribe · Bedrock · EventBridge Scheduler · SNS · **SAM CLI** for infrastructure as code (an AWS open-source tool, which is a bonus) · CloudWatch Logs.

**Region:** `ap-southeast-2` (**Sydney**) for everything. The account started on the Free plan (locked to Sydney), and on Dec 18 we **upgraded to the Paid plan** because the Free plan blocked Transcribe and Bedrock. Remaining credits still apply, and a **$20/month hard spend limit** is set. We stay in Sydney anyway, since everything is already tested there. Always check that the URL contains `ap-southeast-2` (this console version has no region menu on some pages).

**Bedrock models (set by environment variables, so we can change them without touching code):**

| Job                                 | Variable          | Model                                                                                                                                                              | Price per 1M tokens (in / out) |
| ----------------------------------- | ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------ |
| Voice transcript to price (text)    | `TEXT_MODEL_ID`   | **Now: Amazon Nova Lite** (`amazon.nova-lite-v1:0`, on-demand). Switch to Claude Haiku 5.5 (`au.anthropic.claude-haiku-5-5`, $0.11 / $0.55) once access is granted | see Bedrock pricing page       |
| Photos: freshness + expiry (vision) | `VISION_MODEL_ID` | **Claude Sonnet 5.5**                                                                                                                                              | $2.20 / $11.00                 |

- Models are called through **cross-region inference (Geo)**; In-Region is not offered in Sydney. In code, use the **inference profile ID** the Bedrock console shows after selecting Geo (record it in the Setup results table; don't guess it).
- Neither model accepts audio. That is why Transcribe turns speech into text first; the models only see text or images.
- Haiku 5.5 also reads images. If it reads our test packet labels as well as Sonnet, set `VISION_MODEL_ID` to Haiku and save credits (Sonnet is 20x the price).
- Do not use Opus, Kimi or other models: they cost more and add nothing we need. Change models only before the Saturday night feature freeze.

### Key facts we checked

- **Transcribe:** Tamil (`ta-IN`) and Telugu (`te-IN`) are **batch only**. Hindi (`hi-IN`) supports batch and streaming. → **Use batch jobs for every language** (one code path) and show a "Processing… ~10–20 s" state in the UI.
- Transcribe accepts **WebM/Ogg** audio, so the browser's `MediaRecorder` output can be uploaded as is.
- **Polly** only speaks Hindi and Indian English, so don't plan voice replies in Tamil.
- **Textract** doesn't read Indian scripts. Bedrock vision reads printed dates and judges produce in one call.

---

## 4. Data model: DynamoDB single table `MandiPulse`

`PK` / `SK` are strings. Partition = one market on one day.

| Entity      | PK                            | SK                               | Attributes                                                                                   |
| ----------- | ----------------------------- | -------------------------------- | -------------------------------------------------------------------------------------------- |
| Market meta | `MARKET#<marketId>`           | `META`                           | name, lat, lon, feederPoints `[{name, lat, lon}]`                                            |
| Price entry | `MKT#<marketId>#<yyyy-mm-dd>` | `PRICE#<item>#<isoTs>#<stallId>` | item, qty, unit, price, stallId, lang, transcript                                            |
| Price band  | `MKT#<marketId>#<date>`       | `BAND#<item>`                    | low, high, median, n, fogApplied, updatedAt                                                  |
| Badge       | `MKT#<marketId>#<date>`       | `BADGE#<stallId>#<item>`         | mode (produce/packaged), grade, label, bestWithinHrs, mfgDate, expDate, nearExpiry, imageKey |
| Fog alert   | `MKT#<marketId>#<date>`       | `ALERT#FOG`                      | minVisibilityM, worstPoint, multiplier, active, message, checkedAt                           |
| Mode        | `MKT#<marketId>#<date>`       | `MODE`                           | mode: `NORMAL` / `CLEARANCE`                                                                 |
| Flash crate | `MKT#<marketId>#<date>`       | `CLEAR#<stallId>#<item>`         | qty, unit, price, discountPct, badge                                                         |
| Subscriber  | `MARKET#<marketId>`           | `SUB#<email>`                    | email, createdAt                                                                             |

Item names are normalized to lowercase English (`tomato`, `onion`, `spinach`…). Bedrock does the mapping (for example "thakkali" → `tomato`).

**Seed data:** `scripts/seed.py` creates 1 demo market ("Thiruparankundram Sunday Sandhai", Madurai) with 3 feeder points on highways and about 6 stalls × 5 items of prices, so the board and IQR work from the first second of the demo.

---

## 5. API contract (HTTP API, JSON, CORS enabled)

| Method | Path                | Body / Query                                                       | Returns                                                                                                                                                               |
| ------ | ------------------- | ------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| POST   | `/upload-url`       | `{kind: "audio"\|"image", contentType}`                            | `{url, key}` (presigned S3 PUT, 5 min)                                                                                                                                |
| POST   | `/voice`            | `{marketId, stallId, lang, audioKey}`                              | `{jobId}`. 400 if the clip is over 300 KB (~15 s max); 429 when today's voice cap is used up (page: "type the price instead")                                      |
| GET    | `/voice/{jobId}`    | —                                                                  | `{status: "IN_PROGRESS"\|"COMPLETED"\|"FAILED", transcript?, extracted?: {item, qty, unit, price}}`                                                                   |
| POST   | `/prices`           | `{marketId, stallId, item, qty, unit, price, lang, transcript}`    | `{band: {item, unit, low, high, median, n, fogApplied, updatedAt}, priceWarning}` (updated band for that item; `priceWarning` = price is < 0.5× or > 1.5× the median) |
| GET    | `/board/{marketId}` | —                                                                  | `{market, mode, fog, items:[{item, unit, low, high, median, n, fogApplied, updatedAt}], badges:[…], clearance:[…], updatedAt}`                                        |
| POST   | `/inspect`          | `{marketId, stallId, item, imageKey, mode: "produce"\|"packaged", confirmMismatch?}` | `{badge}`. 409 `{mismatch, item, modelItem}` if the photo looks like another item (resend with `confirmMismatch: true` or the model's item); 429 when today's photo cap is used up |
| POST   | `/clearance`        | `{marketId, stallId, item, qty, unit, price, discountPct}`         | `{ok}`                                                                                                                                                                |
| POST   | `/subscribe`        | `{marketId, email}`                                                | `{ok}` (SNS email subscription with a filter policy on marketId)                                                                                                      |

The vendor always sees a **confirm card** before a price is saved, because voice output can be wrong. There's also a typed fallback form.

---

## 6. Core logic

### 6.1 Fair-price band (`pricing.py`)

```
entries = PRICE rows for (market, today, item) from the last 60 minutes
         (if fewer than 3, widen the window to the whole day)
prices  = [e.price for e in entries]
if len(prices) >= 4:
    q1, q3 = percentile(prices, 25), percentile(prices, 75)
    iqr = q3 - q1
    kept = [p for p in prices if q1 - 1.5*iqr <= p <= q3 + 1.5*iqr]
else:
    kept = prices
median = median(kept)
low, high = percentile(kept, 25), percentile(kept, 75)
if high - low < 0.06*median:          # too narrow → ±5% band
    low, high = median*0.95, median*1.05
high = high * fog.multiplier           # fog widens only the upper bound
round both to the nearest ₹1
```

Show **n** (number of stalls reporting) on the board for transparency.

As built (Part 1 step 4): only the **latest price per stall** counts (one stall can't flood the band), and
each band uses **one unit** (the most common one for that item, e.g. spinach per `bunch`), stored as `unit`
on the BAND row. The fog multiplier comes from today's `ALERT#FOG` row (`active` + `multiplier`); without one it is 1.0.

### 6.2 Fog engine (`fog.py`)

- Open-Meteo (free, no key): `https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=visibility,temperature_2m&forecast_hours=6&timezone=Asia/Kolkata`
- Take the **minimum visibility over the next 3 hours** across all feeder points.

| Min visibility | Multiplier | Banner                                                                                       |
| -------------- | ---------- | -------------------------------------------------------------------------------------------- |
| < 200 m        | 1.15       | "🌫️ Dense fog on <route>: trucks likely delayed 2–4 h. Early-morning prices may run higher." |
| 200–1000 m     | 1.07       | "Moderate fog on <route>: possible delays."                                                  |
| > 1000 m       | 1.00       | none                                                                                         |

- Also store the temperature. If it's below 10 °C, add a "Cold wave: leafy greens wilt faster, buy for same-day use" hint.
- **Demo override:** `?simulateFog=150` on the admin endpoint (or an env flag) forces a fog scenario. The video must say on screen that it's **"simulated fog for demo"**. Be honest about this.
- Write the banner text in plain language. Call the multiplier a **transparent heuristic**, not a prediction model.

### 6.3 Bedrock prompts (`prompts.py`)

Models: `TEXT_MODEL_ID` = **Amazon Nova Lite** for now (decided Dec 18, 6:10 PM IST, because Claude access is still pending); switch to Claude Haiku 5.5 by changing the env var in `template.yaml` and redeploying. `VISION_MODEL_ID` = Claude Sonnet 5.5 planned (Nova Lite also reads images, so test it as the stand-in). See section 3. Call them through the `converse` API (photos as an image block), **force JSON output**, cap the output length, and keep test photos small to protect credits.

**Price extraction (text):**

```
You extract a market price from a vendor's spoken sentence. The text may be
Tamil, Hindi, Telugu, English or code-mixed, and may contain ASR errors.
Return ONLY JSON: {"item": "<lowercase English produce name>",
"qty": <number|null>, "unit": "kg|g|piece|bunch|dozen|litre|packet",
"price": <number, rupees per unit>, "confidence": 0-1}
If the price is "X for Y kg", convert to per-unit price.
Transcript: """{transcript}"""
```

**Produce freshness (vision):**

```
You grade loose produce in a market crate photo. Judge only what is visible:
sheen, bruising, wilting, dark spots, mould. Return ONLY JSON:
{"item": "...", "grade": "A|B|C", "label": "short shopper-facing label",
"bestWithinHrs": <int>, "reasons": ["..."], "confidence": 0-1}
Be conservative. If unsure, lower the grade and the confidence.
```

**Packaged expiry (vision):**

```
Read the printed manufacturing and expiry/best-before info on this package
label. Return ONLY JSON: {"product": "...", "mfgDate": "YYYY-MM-DD|null",
"expDate": "YYYY-MM-DD|null", "bestBeforeMonths": <int|null>,
"rawText": "...", "confidence": 0-1}
If only "best before N months from mfg" is printed, compute expDate.
```

Lambda then sets `nearExpiry = expDate - today <= 2 days` and `expired = expDate < today`. **Expired items show a red "Do not sell" badge** and never appear in clearance.

Disclaimer under every badge: _"AI-assisted visual check, not a lab test."_

---

## 7. Frontend (vanilla HTML/CSS/JS on Amplify)

- `index.html`: landing page with a short pitch, links and the QR code for the demo market.
- `vendor.html`: pick a language once (stored in localStorage) → **one big mic button** → "Processing…" → confirm card (item / qty / price, editable) → Save. There's also a "📷 Check freshness" / "📦 Scan expiry" button and, after 4 PM, a "⚡ Flash clear" button.
- `board.html?market=<id>`: big, high-contrast list: item · ₹low–₹high/kg · n stalls · badges. It has a fog/cold banner at the top, a clearance section in CLEARANCE mode, and auto-refreshes every 20 s with an "updated 12 s ago" label.
- Mobile-first, touch targets ≥ 48 px, works on slow 3G (no heavy frameworks), with labels in English and the vendor's language for key buttons.
- The QR code is generated once (any QR library or a static PNG) and committed as `assets/qr-demo.png`.

---

## 8. Repo layout

```
mandipulse/
├── README.md               # pitch, screenshots, live link, architecture diagram, setup
├── CONTEXT.md              # this file
├── template.yaml           # SAM: API, Lambdas, DynamoDB, S3, EventBridge schedules, SNS topic
├── backend/
│   ├── handlers/           # one file per Lambda
│   ├── lib/                # pricing.py, fog.py, prompts.py, bedrock.py, db.py
│   └── requirements.txt
├── frontend/               # index.html, vendor.html, board.html, css/, js/, assets/
├── scripts/seed.py
└── docs/architecture.png
```

---

## 9. Build plan: 3 parts, done one after another

Member A does the full setup, then B and C join (see section 12). **We work one step at a time, one person at a time: no parallel work.** Steps go in the order listed. The person on a step finishes it (deployed + tested), **commits and pushes it themselves**, then the next person runs `git pull` and takes the next step. The others test or review meanwhile. Each part ends with a **checkpoint**: deployed, committed, and a 30-second screen recording saved as backup footage.

### PART 1: Core loop (Fri Dec 18, 3 PM → Sat Dec 19, ~10 AM)

**Goal:** speak a price → it shows up on the public board.

1. Repo + `.gitignore` + this file committed. AWS account, billing alert, region `ap-southeast-2`. Check Bedrock model access (Haiku 5.5 + Sonnet 5.5).
2. `sam init` → `template.yaml` with a DynamoDB table, S3 bucket (CORS), HTTP API and the first Lambdas.
3. `/upload-url`, `/voice`, `/voice/{jobId}` (Transcribe batch + Bedrock extraction).
4. `/prices` + `pricing.py` (IQR band) + `/board/{marketId}`.
5. `seed.py` with demo market data.
6. `vendor.html` (mic → confirm → save) and `board.html` (auto-refresh).
7. Deploy the frontend to Amplify and backend with `sam deploy`. Test on a real phone in Tamil and Hindi.

✅ **Done when:** on a phone, saying "thakkali kilo muppadhu rooba" updates tomato's band on the board within about 30 s, using the live Amplify URL.

### PART 2: Winter intelligence + trust (Sat Dec 19, 10 AM → ~11 PM)

**Goal:** this is what makes it winter-specific and trustworthy.

1. `fog.py` + `refreshFog` Lambda + EventBridge 15-min schedule + fog banner on the board + multiplier in the band. Add the demo-override flag.
2. Cold-wave hint from the temperature.
3. `/inspect` with produce mode (Bedrock vision) → badge on the board.
4. `/inspect` with packaged mode → MFG/EXP → near-expiry and expired badges.
5. UI polish pass: ask someone outside the team to use the vendor page without help and fix whatever confuses them.
6. **Feature freeze at 11 PM.**

✅ **Done when:** the board shows a fog banner with a widened tomato upper band, a freshness badge on one stall and a near-expiry badge on one packet.

### PART 3: Clearance, polish, submission (Sun Dec 20, 9 AM → 8 PM)

**Goal:** finish and ship. No new risky features.

1. _(Only if Parts 1–2 are solid)_ `startClearance` at 16:00 IST via EventBridge + `/clearance` + clearance section on the board + `/subscribe` SNS email. Keep a manual "start clearance now" admin switch for the demo.
2. Architecture diagram (`docs/architecture.png`).
3. README: pitch, screenshots, live link, diagram, AWS services table, setup steps, credits.
4. Record the video (script below), upload to YouTube as unlisted and test in incognito.
5. Writeup and the submission form. **Submit by 8 PM.** One person submits; the others double-check the links.

✅ **Done when:** the form is submitted, and the video and repo links open in an incognito window.

---

## 10. Demo video script (≤ 3:00)

| Time      | Shot                                                                                                                                        |
| --------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| 0:00–0:20 | Hook: "Every winter, fog on Tamil Nadu's highways…" Selvi at 5 AM, unaware trucks are stuck.                                                |
| 0:20–0:35 | MandiPulse in one line + the 3 problems it solves.                                                                                          |
| 0:35–1:20 | **Vendor:** pick Tamil → speak the price → confirm card → saved. (Say: _Amazon Transcribe + Bedrock_.)                                      |
| 1:20–1:50 | **Shopper:** scan the QR → live board → **fog banner** (simulated fog, labeled) → widened band. (Say: _EventBridge + Lambda + Open-Meteo_.) |
| 1:50–2:20 | **Trust:** photo of a crate → freshness badge; packet label → near-expiry badge. (Say: _Bedrock vision_.)                                   |
| 2:20–2:40 | 4 PM clearance → banner + email alert. (Say: _EventBridge + SNS_.)                                                                          |
| 2:40–2:55 | Architecture diagram + a quick flash of the AWS console (DynamoDB items, CloudWatch logs).                                                  |
| 2:55–3:00 | Impact + "Built on AWS" closing card.                                                                                                       |

Record with captions on, Tamil speech subtitled in English, and phone screen recordings rather than emulators.

---

## 11. Submission checklist

- [ ] Repo is public, README complete, no secrets in history
- [ ] Commit history spans Dec 17–20 only
- [ ] Live Amplify URL works on mobile data
- [ ] Video ≤ 3:00, unlisted, plays in incognito, shows AWS clearly
- [ ] Writeup: problem, solution, AWS services and why, AI coding tools used, credits
- [ ] Every member has a verified student status on AWS Builder Center
- [ ] Submitted on the official form before 8 PM IST Dec 20
- [ ] After submitting, tear down nothing until judging is over (keep the live link up)

---

## 12. Setup (Member A first, then B and C join)

> Member A does the full setup (12.1), hands over (12.2), then Members B and C join (12.3).
> Target: setup done by about 5:00 PM, Fri Dec 18, then Part 1 coding starts.

**Rules for everyone**

- Never paste passwords, access keys or secret keys into Claude, GitHub or the team group. Send logins one-to-one.
- Starting a new Claude chat? Attach `CONTEXT.md` first. Chats on different devices can't see each other.

---

### 12.1 Member A: full setup (about 1.5 hours)

#### A1. Create the AWS account

1. Go to **aws.amazon.com**, then **Create an AWS account** (Free Tier).
2. Card verification: an Indian debit or credit card with online transactions enabled. A small amount (about ₹2) is charged and refunded.
3. Choose the **Basic support (free)** plan.
4. Log in as root, then go to **Account name (top right) → Security credentials → Assign MFA** (authenticator app).
5. Never create access keys for root.

#### A2. Create IAM users (3 users, one for each of us)

Our account was created through a Builder ID, so the **"Provide user access to the AWS Management Console" checkbox is missing** and AWS says IAM users are meant for programmatic (CLI) access. Humans can use the console through the **team page** link on the IAM users screen. What we do:

1. Go to **IAM → Users → Create user**. Do this 3 times: `member-a`, `member-b`, `member-c`.
2. Permissions: **Attach policies directly → `AdministratorAccess`**.
3. On each user: **Security credentials → Create access key → Command Line Interface (CLI)**. An access key has **two parts** (Access key ID + Secret access key); the secret is shown **once**. Never paste it into chat, GitHub or the group.
4. Member A uses the console with their Builder ID. For B and C, try the **team page** link in the yellow banner on the IAM users screen (invite by email, they sign in with their own Builder IDs). Backup: B and C work from the terminal with their own CLI keys, and use the console on A's screen when needed.
5. Each person runs `aws configure` with **their own** key. Never share one key.

#### A3. Budget alert

1. Go to **Billing and Cost Management → Budgets → Create budget → Use a template**.
2. Choose **Zero spend budget** (or a monthly cost budget of $5).
3. Add your email now (and B's and C's later). Start it from the **Explore AWS** widget ("Earn AWS credits") to earn $20.

#### A3b. Credits

New accounts get **$100** on sign-up (valid 1 year). Up to **$100 more** ($20 each) comes from 5 Explore AWS activities: Budget, Bedrock playground, Lambda web app (all worth doing), plus EC2 and RDS (optional; delete what you launch right away). A student account does not get extra credits automatically. The **Redeem credit** button is only for promo codes (e.g. from the WeMakeDevs credits form).

#### A4. Region

- Top right: **Asia Pacific (Sydney) `ap-southeast-2`**. Check this every time before you create anything.

#### A5. GitHub repo

1. On GitHub, go to **New repository**: name `mandipulse`, **Public**, description `Voice-first, fog-aware fair-price board for weekly markets. Built on AWS for AWS Winter Hacks 2026.` Leave README, .gitignore and license **unticked** (we add our own in A10).
2. **Settings → Collaborators → Add people** → add B and C. They must accept the email invite.

#### A6. Bedrock model access (most important)

1. Open the console with the URL containing `ap-southeast-2` (e.g. `https://ap-southeast-2.console.aws.amazon.com/bedrock-runtime/home?region=ap-southeast-2`). If a "Region unavailable" box appears, click **Return to Asia Pacific (Sydney)**. Do **not** activate advanced features.
2. Left menu → **Models** → search **Claude**. Open **Claude Haiku 5.5** (use 4.5 only if 5.5 isn't listed or errors). Keep **inference routing = Geo**.
3. If it asks for **use case details**, fill in the form:
   - Use case: _"Student hackathon project (AWS Winter Hacks). Extract structured price data from market vendors' speech and read produce/packaging photos."_
   - Website: the repo URL (or `https://github.com/<username>` until the repo exists).
4. **Haiku text test** (open in workbench):
   `Extract JSON {item, qty, unit, price} from: "thakkali 50 kilo, kilo muppadhu rooba"` → tomato, 50, kg, 30.
5. **Photo test on both models** (same packet label photo, Haiku 5.5 then Sonnet 5.5):
   `Read the printed MFG and EXP dates. Return ONLY JSON: {"mfgDate":"YYYY-MM-DD|null","expDate":"YYYY-MM-DD|null","rawText":"..."}`
   Keep the cheaper model if it reads the dates correctly and says `null` instead of guessing.
6. Start the first test from the **Explore AWS** widget (Console Home, filter "Earn AWS credits") so it counts for the $20 Bedrock credit.
7. **Write down the model names and the inference profile IDs** (Geo) that work, and fill in the Setup results table.

#### A7. Transcribe test

1. Record a 5–10 s Tamil voice note on your phone, e.g. _"thakkali kilo muppadhu rooba"_, plus one in Hindi.
2. Go to **S3 → Create bucket** `mandipulse-test-<random>` (Sydney) and upload both clips.
3. Go to **Amazon Transcribe → Transcription jobs → Create job** → language **Tamil (ta-IN)** → input is the S3 file → Create. Wait about 30 s and read the transcript.
4. Repeat with **Hindi (hi-IN)**.
5. Note the quality: OK, bad, or unusable.
6. **Delete the test bucket.** SAM will create the real one later.

#### A8. Fog data source test (Open-Meteo, free, no key)

Open this in a browser:

```
https://api.open-meteo.com/v1/forecast?latitude=9.93&longitude=78.12&hourly=visibility,temperature_2m&forecast_hours=6&timezone=Asia/Kolkata
```

Check that `hourly.visibility` (metres) and `hourly.temperature_2m` come back.

#### A9. Your laptop

| Tool        | Windows                                               | macOS                        |
| ----------- | ----------------------------------------------------- | ---------------------------- |
| Git         | git-scm.com installer                                 | `brew install git`           |
| Python 3.12 | python.org installer (**tick "Add to PATH"**)         | `brew install python@3.12`   |
| AWS CLI v2  | MSI from the AWS CLI docs                             | `.pkg` from the AWS CLI docs |
| AWS SAM CLI | MSI from "Installing the AWS SAM CLI" in the AWS docs | `brew install aws-sam-cli`   |
| Editor      | VS Code                                               | VS Code                      |

(Linux: `apt` for git and python, and the zip installers from the AWS docs for the CLI and SAM. Docker isn't needed.)

Create **your** access key: go to **IAM → Users → member-a → Security credentials → Create access key → Command Line Interface (CLI)**. Copy both keys; the secret is shown only once.

```bash
aws configure
# Access Key ID / Secret: yours   Region: ap-southeast-2   Output: json

git --version && python --version && aws --version && sam --version
aws sts get-caller-identity     # must show member-a, NOT root
```

#### A10. Repo files and first commit

```bash
git clone https://github.com/<you>/mandipulse.git
cd mandipulse
git config user.name "Your Name"
git config user.email "your-github-email"

mkdir -p backend/handlers backend/lib frontend/css frontend/js frontend/assets scripts docs
touch backend/handlers/.gitkeep backend/lib/.gitkeep frontend/css/.gitkeep frontend/js/.gitkeep frontend/assets/.gitkeep scripts/.gitkeep docs/.gitkeep
# copy CONTEXT.md into this folder
```

Create `.gitignore` (or add to it, if GitHub made one) with these lines:

```
# MandiPulse
.aws-sam/
.env
*.pem
*.csv
.DS_Store
node_modules/
```

Create `README.md` with:

```markdown
# MandiPulse 🌫️🥬

Voice-first, fog-aware fair-price board for India's weekly markets.
Built by **Team Latent Squad** for AWS Winter Hacks 2026.

See `CONTEXT.md` for the plan and setup.
```

```bash
git add .
git commit -m "chore: initialize MandiPulse repo with project context, README and gitignore"
git push origin main
```

#### A11. Member A checklist (status Dec 18, 6:20 PM IST)

- [x] AWS account created (root MFA: confirm it's on)
- [x] IAM users `member-a`, `member-b`, `member-c` created (Dec 18, 6:28 PM IST); B and C received their CLI keys privately
- [x] Budget / spend limit on ($20/month hard limit), region Sydney
- [x] Repo created (`latent_trio-mandipulse`). [ ] B and C invited as collaborators
- [x] Bedrock text test passes with **Nova Lite** (Haiku still denied). [ ] Image test (Nova Lite as stand-in) not done yet; can wait until Part 2
- [x] Transcribe Tamil done. [ ] Hindi test (optional). [x] Test bucket `mandipulse-test-539883645698` deleted (Dec 20)
- [x] Open-Meteo works
- [ ] Laptop: confirm `git`, `python`, `aws`, `sam` versions and that `aws sts get-caller-identity` shows `member-a`
- [x] First commit pushed

---

### 12.2 Handover: A → B and C

**A creates one IAM user + one CLI access key per member** (the console's "console access" checkbox is missing on our Builder-ID account, so B and C use the CLI, and look at AWS console pages on A's screen when needed):

1. AWS console → **IAM → Users → Create user** → name `member-b` → Next → **Attach policies directly** → tick `AdministratorAccess` → Next → **Create user**.
2. Click `member-b` → **Security credentials** tab → **Create access key** → choose **Command Line Interface (CLI)** → tick the confirmation → Next → **Create access key**.
3. The page shows the **Access key ID** and **Secret access key** once. Click **Download .csv file** and keep it safe (never commit it; `*.csv` is in `.gitignore`).
4. Give the two values to member B **privately**: in person, or a direct message that you delete afterwards. **Never** the team group, GitHub, email threads, or any Claude chat.
5. Repeat for `member-c`.
6. GitHub repo → **Settings → Collaborators → Add people** → add B and C.

If a key is ever pasted somewhere public or into a chat: IAM → that user → Security credentials → **Deactivate + Delete** the key and create a new one.

Then send each person this message (privately, with their key) and post the non-secret parts in the team group:

```
Hi! You're set up for MandiPulse.

IAM user: member-b   (access key ID + secret sent to you separately; never share them)
Region:   ap-southeast-2 (Sydney)
Repo:     https://github.com/MOULIDHARAN-R/latent_trio-mandipulse  (accept the GitHub invite email first)
Text model: Amazon Nova Lite (amazon.nova-lite-v1:0)

Clone the repo, open CONTEXT.md and follow section 12.3.
Open a new chat in our Claude project (winter hacks) and say "I'm Member B"; Claude will guide you.
Message me when you see ✅.
```

---

### 12.3 Members B and C: joining (about 30 min each)

> **Claude, if you are helping Member B or C:** walk them through B1-B9 below one step at a time, check each result before moving on, and never ask them to paste their access key or secret into the chat. After B9, find the first unchecked step in section 9 / "Next for Member A" / the Status log and tell them whether it's their turn (one step at a time, one person at a time).

You don't create anything in AWS yourself. You only connect to what A set up.
**Using Claude:** log in to the team's Claude account, open the **winter hacks** project, start a **new chat**, and say _"I'm Member B"_ (or C). Claude reads this file and walks you through your setup or your current step. Claude Code opened inside the repo folder works too (it reads `CLAUDE.md`).

#### B1. Accept invites

1. **GitHub:** open the invite email from GitHub → **Accept invitation**.
2. **AWS:** you have no console login; you get an access key ID + secret from A privately. Need to see a console page? Ask A to share their screen.

#### B2. Know where things are (5 min)

Ask A to show these once: **Lambda**, **API Gateway**, **DynamoDB**, **S3**, **Bedrock → Playground**, **CloudWatch → Log groups** (where Lambda errors appear), **Amplify** (website hosting).

#### B3. Install tools on your laptop

Same table as **A9** in 12.1: Git, Python 3.12, AWS CLI v2, AWS SAM CLI, VS Code (and Claude Code if you use it).

#### B4. Keep your key safe

- Never paste it into Claude, GitHub, the group, or any file inside the repo.
- Only place it goes: the `aws configure` prompt (B5), which saves it in your user folder (`~/.aws/`), outside the repo.

#### B5. Connect your laptop

```bash
aws configure
# AWS Access Key ID:     <from A>
# AWS Secret Access Key: <from A>
# Default region name:   ap-southeast-2
# Default output format: json
```

#### B6. Get the repo

```bash
git clone https://github.com/MOULIDHARAN-R/latent_trio-mandipulse.git
cd latent_trio-mandipulse
git config user.name "Your Name"
git config user.email "your-github-email"
```

#### B7. Check everything

```bash
git --version
python --version          # 3.12.x  (mac/linux: python3)
aws --version
sam --version
aws sts get-caller-identity   # must show YOUR username (member-b / member-c)
```

#### B8. Prove git works (one tiny commit each)

Add your name to the README under a **Team** heading:

```markdown
## Team

- <Member A name>
- <Your name>
```

```bash
git pull --rebase
git add README.md
git commit -m "docs: add <your name> to team list"
git push origin main
```

If the push is rejected, run `git pull --rebase` and push again.

#### B9. Member B / C checklist

- [ ] GitHub invite accepted
- [ ] `aws configure` done with my own key, region Sydney
- [ ] Tools installed, all 5 check commands work
- [ ] `aws sts get-caller-identity` shows my own username
- [ ] Repo cloned and my README commit pushed
- [ ] Student status verified on AWS Builder Center

Post ✅ in the group when done.

---

### Team git rules (everyone)

- **All three members (A, B, C) pull, commit and push** their own work directly to `main`. Collaborator access is needed (A invites B and C).
- Run `git pull --rebase` **before you start** and **before every push**.
- Make small commits often: `feat:`, `fix:`, `chore:`, `docs:`.
- Say in the group which file you're editing. Don't edit the same file at the same time.
- Never commit keys, passwords, `.env` or `.csv` files.

### Common problems

| Problem                                  | Fix                                                                                    |
| ---------------------------------------- | -------------------------------------------------------------------------------------- |
| `aws` / `sam` not found after installing | Close and reopen the terminal (Windows: restart VS Code)                               |
| `get-caller-identity` shows root         | Wrong keys. Delete root keys and create keys for your IAM user                         |
| Bedrock "access denied"                  | Form not submitted or wrong region. Use the model ID and region from the Setup results |
| Transcribe job fails                     | Convert the audio to mp3 or wav; keep the bucket and job in the same region            |
| Card verification fails                  | Try another card with online or international transactions enabled                     |
| GitHub push rejected                     | `git pull --rebase`, then push again                                                   |
| Can't see the repo                       | Accept the collaborator invite email first                                             |

---

### Setup results (Member A fills this in after 12.1)

| Item                                      | Value                                                                                                                                                                                                                                         |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| AWS region                                | ap-southeast-2 (Sydney). Account upgraded to PAID plan on Dec 18 (Free plan blocked Transcribe and Bedrock); $140 credits still apply; $20 monthly hard spend limit set                                                                       |
| Text model IN USE                         | **au.anthropic.claude-haiku-4-5-20251001-v1:0** (Claude Haiku 4.5, AU cross-region profile) since Dec 19, 5:30 PM IST. Was amazon.nova-lite-v1:0 (still the fallback)                                                                         |
| Text model (Haiku 5.5) ID                 | anthropic.claude-haiku-5-5 / au.anthropic.claude-haiku-5-5: still AccessDenied on Dec 19, 5:20 PM IST (support case #179759329300320). Haiku 4.5 works                                                                                        |
| Text model inference profile ID (Geo)     | au.anthropic.claude-haiku-5-5 (shown by the console for Sydney)                                                                                                                                                                               |
| Vision model (Sonnet 5.5) ID / profile ID | Using **au.anthropic.claude-haiku-4-5-20251001-v1:0** (Claude Haiku 4.5) since Dec 19, 5:30 PM IST, via `VisionModelId`. Nova Lite / Nova Pro (`amazon.nova-pro-v1:0`, access OK) are fallbacks. Sonnet 5.5 not tested                        |
| Haiku vs Sonnet photo test result         | Sonnet not tested. Same tomato photo: Nova Lite → Grade A "fresh cherry tomato" (0.9); Haiku 4.5 → Grade B "minor surface marks", noticed a small dark spot (0.75), 3.4 s. Nova Lite read the milk label `28/08/26 27/05/27` correctly (0.95)                  |
| Transcribe Tamil quality (Sydney)         | Works (ta-IN, batch). Output is Tamil script with digits and the rupee sign, e.g. `தக்காளி கிலோ ₹99.` Heard item and unit correctly. Misheard price: said 9, got 99. So a confirm-and-edit screen and a fair-price-band warning are mandatory |
| Transcribe Hindi quality (Sydney)         | Works (hi-IN, batch, Dec 19 phone test). Output is Devanagari with digits and the rupee sign: said "tamatar tees rupaye kilo", got `टमाटर ₹30 किलो` → tomato ₹30/kg, no edit needed                                                            |
| Repo URL                                  | https://github.com/MOULIDHARAN-R/latent_trio-mandipulse                                                                                                                                                                                       |
| Open-Meteo works?                         | Yes (Dec 18): Madurai returned hourly visibility (~16-20 km) and temperature_2m                                                                                                                                                               |

### Status log (Dec 18, evening)

- Free plan blocked Transcribe ("available on a paid plan") and, we believe, Bedrock. We upgraded to Paid on Dec 18 17:27 IST. Remaining credits carry over (AWS FAQ). Hard spend limit $20/month set; email alerts at 50/75/90%.
- Bedrock: before the upgrade every model returned `400 Operation not allowed`. After the upgrade, Claude Haiku 5.5 returns `AccessDeniedException ... not available for this account`. The Anthropic use-case form was submitted at about 17:45 IST. Still denied right after. Expect 10-30 min delay; AWS support case #179759329300320 (Bedrock Allowlisting) is open.
- Dec 18, 18:10 IST retest: Claude Haiku 5.5 (AU profile) still `AccessDeniedException`.
- **Nova Lite works** in Sydney (model ID `amazon.nova-lite-v1:0`, on-demand, ~300 ms). Tests:
  - Romanised Tamil "thakkali 50 kilo, kilo muppadhu rooba" -> item "thakkali", qty 50, unit "kilo", **price 300 (wrong, should be 30)**. It does not understand spoken Tamil number words.
  - Real Transcribe output "தக்காளி கிலோ ₹99." -> {"item":"Tomato","qty":null,"unit":"kg","price":99} (correct). Works well when Transcribe already gives digits + rupee sign.
  - So Nova Lite is usable as the text model for Transcribe output; keep confirm-and-edit and the fair-price-band check.
- DECISION (Dec 18, 6:10 PM IST): use Nova Lite as `TEXT_MODEL_ID` now; switch to Haiku when the support case is resolved.
- Fallback if no LLM by Dec 18, 6 PM IST (or by Dec 19 morning at the latest): Transcribe -> rule-based parser (Tamil/Telugu/Hindi item word list + number after the rupee sign) -> confirm-and-edit screen. Keep `TEXT_MODEL_ID` / `VISION_MODEL_ID` as env vars so Bedrock can be added back.
- Test bucket `mandipulse-test-539883645698` (Sydney): **deleted Dec 20** (held only one test voice clip).
- **Part 1 step 2 DONE (Dec 18, 6:40 PM IST).** Stack `mandipulse` deployed in `ap-southeast-2` with `sam build && sam deploy` (settings saved in `samconfig.toml`, so later deploys are just `sam build && sam deploy`). Created: DynamoDB table `MandiPulse` (on-demand), S3 bucket `mandipulse-mediabucket-qf1ucizq13n2` (CORS, 7-day expiry), HTTP API, `GetBoardFunction`.
  - **ApiUrl:** `https://qlerd8uuwl.execute-api.ap-southeast-2.amazonaws.com`
  - `GET /board/demo` returns HTTP 200 with `{"market":{"id":"demo"},"mode":"NORMAL","fog":null,"items":[],"badges":[],"clearance":[],...}` (empty until `seed.py` runs).
  - Gotcha: `sam build` needs **Python 3.12** on the laptop (it refused 3.13). Install it (`winget install Python.Python.3.12`) and put it first on PATH, or use `sam build --use-container` with Docker.

- **Part 1 step 3 DONE and LIVE-TESTED (Member B, Dec 19, ~15:30 IST).** `sam build && sam deploy` succeeded (same ApiUrl). `python scripts/smoke_voice.py <ApiUrl> tamil.m4a ta-IN` passed end to end in about 11 s: Transcribe `ta-IN` returned `தக்காளி கிலோ ₹30.` and Nova Lite extracted `{item: tomato, qty: null, unit: kg, price: 30, confidence: 0.9}`. Phone `.m4a` clips work (the key is stored as `audio/<id>.mp4`). Hindi not tested yet. Next owner: Member C, step 4.
  - Windows tip: run `sam` in **PowerShell**, not Git Bash, from the repo folder, with Python 3.12 first on PATH for that window: `$py312=(Get-Command python3.12).Source; $env:Path=(Split-Path $py312)+";"+$env:Path`.
  - Details of the step 3 code: Files: `backend/handlers/get_upload_url.py`, `start_voice.py`, `get_voice.py`; `backend/lib/bedrock.py`, `prompts.py`, `http.py`; 3 new functions + IAM in `template.yaml`; `scripts/test_voice.py` (offline, 20 tests pass: `python scripts/test_voice.py`); `scripts/smoke_voice.py` (live end-to-end test).
  - `POST /upload-url` -> `{url, key, contentType}`. Key is `audio/<uuid>.<ext>` or `images/<uuid>.<ext>`. **The browser PUT must send the same `Content-Type` header** it asked for (e.g. `audio/webm`; a `;codecs=opus` suffix is stripped when signing, so send plain `audio/webm`). Allowed audio: webm, ogg, mp4, m4a, mp3, wav, flac. Images: jpeg, png, webp.
  - `POST /voice` accepts `lang` as `ta-IN`/`hi-IN`/`te-IN`/`en-IN` or short `ta`/`hi`/`te`/`en`. All four of marketId, stallId, lang, audioKey are required. Starts a Transcribe batch job (jobId = 32-char hex), transcript lands in `transcripts/<jobId>.json` in the media bucket.
  - `GET /voice/{jobId}` -> `{status:"IN_PROGRESS"}` | `{status:"FAILED", reason}` | `{status:"COMPLETED", transcript, extracted:{item,qty,unit,price,confidence}|null}`. If Bedrock fails, `extracted` is null and `extractError` is set (the page must then show the typed form prefilled with the transcript). Clean results are cached in S3 `results/<jobId>.json`, so polling never calls Bedrock twice. Unit is normalized to kg/g/piece/bunch/dozen/litre/packet (unknown becomes kg). Items are lowercase English.
  - The extraction prompt has 3 extra hint lines versus the section 6.3 base prompt (rupee sign/rooba = price, "kilo" with no quantity = qty null, thakkali/vengayam/kothamalli map). Based on the Dec 18 Nova Lite tests.
  - Bedrock IAM is `bedrock:InvokeModel` on `*`, so switching `TextModelId` to the Haiku Geo profile needs no IAM change.
- **Part 1 step 4 DONE (Member C, Dec 19, 3:25 PM IST).** Deployed with `sam build && sam deploy` (stack `mandipulse`). This deploy also pushed the current step 3 code (the 3 voice Lambdas were already in the stack from an earlier deploy; Member B should still run `scripts/smoke_voice.py` and update their row).
  - Files: `backend/lib/pricing.py` (IQR band, section 6.1), `backend/handlers/submit_price.py` (`POST /prices`), `SubmitPriceFunction` in `template.yaml` (DynamoDB CRUD on the table), `get_board.py` now returns `unit` + `updatedAt` per item, `scripts/test_pricing.py` (offline, 16 tests pass: `python scripts/test_pricing.py`).
  - `POST /prices` validates (marketId/stallId/item required, no `#`; price 0-100000; qty positive or null; unit in kg/g/piece/bunch/dozen/litre/packet, default kg), lowercases the item, saves the PRICE row, recomputes and saves `BAND#<item>`, returns `{band, priceWarning}`.
  - `priceWarning` is true when the price is below 0.5× or above 1.5× the band median (needs at least 2 stalls). Use it on the vendor page for a "Check this price?" note after saving. We don't use "outside low-high" for this, because the band is the middle half of prices, so honest prices often fall outside it.
  - Live test on the throwaway market `test-c` (rows deleted afterwards): stalls at 28 / 30 / 32 / **99** → band ₹29-31, median 30, n=4, the 99 is dropped by the IQR filter and returns `priceWarning: true`. `GET /board/test-c` showed the band with `unit: "kg"`. Bad input returns 400.
  - Gotcha: on Windows, put Python 3.12 first on PATH for `sam build` (`$env:PATH = "<...>\Python312;" + $env:PATH` in PowerShell).

- **Part 1 step 5 DONE (Member A, Dec 19).** `scripts/seed.py` seeds market `demo` for **today (IST)**:
  - Writes `MARKET#demo` / `META`: name "Thiruparankundram Sunday Sandhai", city Madurai, lat 9.8806 / lon 78.0711, and 3 `feederPoints` `[{name, lat, lon}]`: NH44 Dindigul-Madurai (Vadipatti) 10.0837/77.9616, NH38 Trichy-Madurai (Melur) 10.0318/78.3389, NH44 Virudhunagar-Madurai (Tirumangalam) 9.8222/77.9843. The fog engine (Part 2) reads these.
  - POSTs 6 stalls (`stall-01` … `stall-06`) × 5 items to the live `/prices` (tomato, onion, potato per `kg`; spinach, coriander per `bunch`), so the bands come from the real Lambda.
  - Run: `py -3.12 scripts/seed.py` (API URL read from the `mandipulse` stack outputs, or `--api <url>`). Needs `boto3` on the laptop (`py -3.12 -m pip install --user boto3`) and your own `aws configure` login.
  - Safe to run twice: it skips (stall, item) pairs already seeded today. `--reset` deletes **only the seed stalls'** PRICE rows for today and re-posts them; real vendors' rows are never touched. **Vendor page (step 6): don't use `stall-01`…`stall-06` as real stall IDs.**
  - **Re-run it on the recording/demo day**, since data is per day.
  - Live result (Dec 19): `GET /board/demo` shows the market name and coriander ₹10-12/bunch, onion ₹41-46/kg, potato ₹34-38/kg, spinach ₹15-18/bunch, tomato ₹29-32/kg (median 30), n=6 each. Tested first run, second run (0 posted, 30 skipped) and `--reset`.

- **Part 1 step 6 DONE (Member A, Dec 19, ~4:10 PM IST; B was busy, so A took it).** Vanilla HTML/CSS/JS, no libraries, no build step.
  - Files: `frontend/vendor.html`, `frontend/board.html`, `frontend/css/style.css`, `frontend/js/config.js` (API URL + default market `demo`), `frontend/js/common.js` (fetch helper, item names in ta/hi/te, safe DOM builder), `frontend/js/vendor.js`, `frontend/js/board.js`.
  - `vendor.html?market=<id>` (default `demo`): first visit picks language (ta-IN / hi-IN / te-IN / en-IN) + stall name, saved in localStorage (`mp.lang`, `mp.stall`; "change" link to redo). `stall-01`…`stall-06` are refused (seed stalls). Big mic button: tap to start, tap to stop (auto-stop 15 s). Flow: `POST /upload-url` → PUT to S3 with plain Content-Type (`audio/webm` on Chrome/Android, `audio/mp4` on iPhone) → `POST /voice` → poll `GET /voice/{jobId}` every 2.5 s (gives up after 120 s) → confirm card (item / price / unit / qty, editable, transcript shown) → `POST /prices` → "Saved" + today's band + the `priceWarning` note. "Type the price instead" opens the same card empty (also used when `extracted` is null). Key buttons are labeled in English + the vendor's language.
  - `board.html?market=<id>` (default `demo`, `&lang=hi|te` for the second item-name language, Tamil by default): item · ₹low–₹high /unit · n stalls · typical (median) · "🌫️ fog-adjusted" tag. Refreshes every 20 s and when the tab is reopened, with an "updated N s ago" label. Already shows a fog banner (`fog.active` + `fog.message`), an optional `fog.coldMessage` banner, a clearance section when `mode` is `CLEARANCE`, and badge chips per item (`grade`/`label`, or `nearExpiry`/`expired`/`expDate`). **Part 2: make `refreshFog` write `message` (and `coldMessage` for the cold-wave hint) on `ALERT#FOG` so they show with no frontend change.**
  - Tested (Chrome, served locally from `127.0.0.1`, against the live API): board for `demo` shows the 5 seeded items; vendor setup + reserved-stall check; typed save on throwaway market `test-a` (₹30 → band shown; then ₹99 → "Check this price?" warning); the voice path from the browser origin with B's `tamil.m4a` (S3 PUT 200, Transcribe + Nova Lite → `தக்காளி கிலோ ₹30.` → tomato ₹30/kg in 8 s). `test-a` rows deleted afterwards. **Not tested yet: the live mic on a real phone** (needs HTTPS, so do it on the Amplify URL in step 7).
  - Local preview: `py -3.12 -m http.server 8765` in the repo folder, then open `http://127.0.0.1:8765/frontend/board.html` (the mic works on `127.0.0.1`/`localhost` too).

- **Part 1 step 7 DONE: Part 1 CHECKPOINT PASSED (Member C, Dec 19, ~4:20 PM IST).**
  - **Live app (Amplify Hosting, Sydney):** vendor https://main.ddxuc9nlh3jja.amplifyapp.com/vendor.html · board https://main.ddxuc9nlh3jja.amplifyapp.com/board.html?market=demo (the bare URL is a 404 until there is an `index.html`, Part 3).
  - Deployed with `py -3.12 scripts/deploy_frontend.py` (new): Amplify app `mandipulse` (id `ddxuc9nlh3jja`), branch `main`, **manual zip deploy** of the contents of `frontend/`, with no build step and no env vars. It needs no GitHub token. **A manual deploy does NOT update on git push: whoever changes `frontend/` must re-run the script** (same app, same URL). Cost: a 12 KB static site, so a fraction of a cent; budget actual spend was $0.00 at deploy time.
  - No backend change was needed: API and S3 CORS are `*`.
  - Phone test: **iQOO (Android), Chrome**, so webm audio, on the HTTPS Amplify URL. Mic permission prompt OK, no errors.
    - Tamil (stall `selvi`): said "thakkali kilo muppadhu rooba" → Transcribe `தக்காளி கிலோ ₹30.` → tomato ₹30/kg, saved without edits.
    - Hindi (stall `arjun`): said "tamatar tees rupaye kilo" → Transcribe `टमाटर ₹30 किलो` → tomato ₹30/kg, saved without edits.
    - Board `demo` tomato after both: ₹29-32/kg, median 30, n=8 (6 seed stalls + 2 phone stalls), within the 20 s refresh.
  - Not tested: iPhone Safari (mp4 audio), Telugu.

- **Part 2 steps 1-2 DONE: fog engine + cold-wave hint (Member A, Dec 19, ~5 PM IST).** Deployed with `sam build && sam deploy` (same stack and ApiUrl). No frontend change was needed.
  - Files: `backend/lib/fog.py` (Open-Meteo fetch + pure `assess()`: minimum visibility over the next 3 h across all `feederPoints` → < 200 m ×1.15 dense, 200-1000 m ×1.07 moderate, else ×1.00; minimum temperature < 10 °C → `coldMessage`), `backend/handlers/refresh_fog.py`, `RefreshFogFunction` in `template.yaml` (timeout 30 s, env `MARKET_IDS=demo`, DynamoDB CRUD, **EventBridge Scheduler `rate(15 minutes)`**, schedule `RefreshFogFunctionEvery15Min` ENABLED; new stack output `RefreshFogFunctionName`), `scripts/fog_demo.py`, `scripts/test_fog.py` (offline, 12 tests pass: `py -3.12 scripts/test_fog.py`).
  - `ALERT#FOG` row fields: `minVisibilityM, worstPoint, multiplier, active, message, minTempC, coldMessage, simulated, simulatedUntil` (only while simulating), `checkedAt`. `active` = multiplier > 1 (cold alone doesn't change prices). When the effective multiplier changes, refreshFog **recomputes every `BAND#<item>` for today**, so the board widens or shrinks straight away. If Open-Meteo is unreachable, the old alert is kept.
  - `pricing.fog_multiplier()` now uses a consistent read (so the recompute sees the alert that was just written). `test_pricing.py`'s fake table accepts that kwarg, and all 16 tests still pass.
  - **Demo override = direct Lambda invoke, no public URL** (DECISION Dec 19: an open `?simulateFog=` endpoint would let anyone put fog on the live board). Uses your own AWS CLI login:
    - `py -3.12 scripts/fog_demo.py on` → dense fog 150 m for 120 min. Options: `--vis 600` (moderate), `--cold 8` (cold-wave hint too), `--minutes 30`.
    - `py -3.12 scripts/fog_demo.py off` → ends the simulation and re-checks real weather now. `check` = same as the schedule.
    - Banners start with **"Simulated fog for demo:"** / "Simulated for demo:", as section 6.2 requires. A simulation survives the 15-min schedule until `simulatedUntil`, so it won't vanish mid-recording.
  - Live test (Dec 19, Madurai real weather: ~17 km visibility, 25.6 °C, so no alert): `on --cold 8` → board on Amplify showed both banners, every item tagged "🌫️ fog-adjusted", tomato ₹29-32 → **₹29-36**/kg (only the upper bound moves), onion ₹43-46 → ₹43-52. `check` during the simulation was skipped; `off` restored ₹29-32 and `active: false`. **The demo market is left with simulation OFF.**
  - Cost: about 2,900 Lambda runs/month + 3 Open-Meteo calls each (free, no key). Within the free tier.

- **Part 2 steps 3-4 DONE (Member C, Dec 19, ~5:10 PM IST): `/inspect` freshness + expiry badges.** Backend `sam deploy`ed, frontend redeployed with `scripts/deploy_frontend.py`.
  - Files: `backend/handlers/inspect_photo.py` (`POST /inspect`; named so it can't shadow Python's `inspect` module), `backend/lib/bedrock.py` (`invoke_image_json`: Converse with an image block, temperature 0, max 400 tokens), `backend/lib/prompts.py` (freshness + expiry prompts from 6.3; the expiry prompt adds "Indian labels are day-first", "never guess a date" and today's date), `InspectFunction` + `VisionModelId` parameter in `template.yaml` (Timeout 29 s, 512 MB, S3 read, DynamoDB CRUD, `bedrock:InvokeModel` on `*`), `scripts/test_inspect.py` (14 offline tests). All suites pass: inspect 14, voice 20, pricing 16, fog 12 (on Windows run with `PYTHONIOENCODING=utf-8`, or `test_fog` fails printing the 🌫️ emoji).
  - `/inspect` reads `images/<id>.jpg|png|webp` from S3 (max 3.75 MB, Bedrock's limit), calls `VISION_MODEL_ID`, writes `BADGE#<stallId>#<item>` with `item, stallId, mode, grade, label, bestWithinHrs, reasons, mfgDate, expDate, bestBeforeMonths, nearExpiry, expired, rawText, confidence, modelItem, imageKey, model, checkedAt`. **The Lambda decides the dates, not the model:** `expired` = exp < today (IST); `nearExpiry` = not expired and exp - today <= 2 days; if only "best before N months" is printed, exp = mfg + N months. `item` is required for produce (so the badge sits under that price row); for packaged it falls back to the model's product name. Bedrock errors return 502 and write nothing. One badge per stall + item: a new photo overwrites it.
  - Vendor page: "Photo check" card under the mic, with an Item field and "📷 Check freshness" / "📦 Scan expiry" buttons (labels in English + the vendor's language), `<input type=file accept=image/* capture=environment>`. The browser shrinks photos to max 1024 px JPEG (quality 0.8) before `POST /upload-url` → PUT → `POST /inspect`, then shows the result + "AI-assisted visual check, not a lab test".
  - **Local item names:** `common.js` `normalizeItem()` maps Tamil/Hindi/Telugu script and romanized words (தக்காளி, टमाटर, thakkali, tamatar, vengayam, pyaz, aloo, keerai, kothamalli, dhaniya…) to the English key, with Unicode NFC so Hindi nukta letters match. Used in the photo card **and** the price confirm card; the item suggestions show local names. Unknown non-English words: `/inspect` uses the model's English item name instead.
  - **Board gap fixed:** `board.js` shows badges whose item has no price row (packets like milk/cheese) in a new "📦 Packaged goods checked" section; chips now include the stall name.
  - Live test (iQOO, Chrome, stall `mouli`): tomato crate → Grade A "fresh cherry tomato", 24 h ✅; milk label `28/08/26 27/05/27` → EXP 2027-05-27, "Good until" ✅ (badge deleted afterwards). **Still to do: a real near-expiry packet (and optionally an expired one + a wilted vegetable) for the Part 2 "done when"**; no code change expected. Don't fake dates.
  - Cost: Nova Lite, a few calls at 1024 px, a fraction of a rupee each.
- **DECISION (Dec 19, 5:30 PM IST, Member C): both Bedrock jobs now use Claude Haiku 4.5** (`au.anthropic.claude-haiku-4-5-20251001-v1:0`). Haiku 5.5 is still `AccessDeniedException`, but Haiku 4.5 works on this account (CONTEXT A6 already named 4.5 as the fallback).
  - Tests before switching: extraction prompt on `தக்காளி கிலோ ₹30.` → tomato ₹30/kg (0.95), `टमाटर ₹30 किलो` → tomato ₹30/kg, and **`thakkali 50 kilo, kilo muppadhu rooba` → tomato, qty 50, ₹30/kg** (Nova Lite gave ₹300 on Dec 18). Live after deploy: `/inspect` on the tomato photo → Grade B in 3.4 s with `model` = Haiku 4.5; `scripts/smoke_voice.py` with `tamil.m4a` → tomato ₹30/kg (0.95). Haiku wraps JSON in ``` fences; `parse_json_text` already strips them. No IAM change (`bedrock:InvokeModel` on `*`).
  - How: `TextModelId` / `VisionModelId` defaults in `template.yaml` changed, deployed with `sam deploy --parameter-overrides "TextModelId=au.anthropic.claude-haiku-4-5-20251001-v1:0 VisionModelId=au.anthropic.claude-haiku-4-5-20251001-v1:0"`. **Gotcha:** on an existing stack SAM keeps a parameter's previous value, so changing only the default gives "No changes to deploy"; pass `--parameter-overrides` once. Later plain `sam deploy`s keep Haiku.
  - Roll back to Nova if needed: the same command with `amazon.nova-lite-v1:0` (or `amazon.nova-pro-v1:0` for photos).
  - Cost: Haiku 4.5 costs more per token than Nova Lite, but our calls are tiny (a few hundred tokens of text; one 1024 px photo is roughly 1-1.5k input tokens), so still well under ₹1 per photo.

- **Hardening after an edge-case review (Member A, Dec 19, ~5:50 PM IST).** Backend `sam deploy`ed and frontend redeployed (`deploy_frontend.py`). All offline suites pass: voice 24, pricing 19, fog 12, inspect 19.
  - **Why:** the API is public with no login and its URL is in the repo, and `/voice` (Transcribe) + `/inspect` (Bedrock) cost money. A script could hit the **$20 hard spend limit, and AWS would then block the services, taking the live demo down during judging.**
  - **Throttling:** HTTP API `DefaultRouteSettings` burst 20 / rate 10 req/s on every route (verified on the live stage).
  - **Daily caps** (`backend/lib/quota.py`, atomic counter row `QUOTA#<yyyy-mm-dd>` / `voice|inspect` in the table): `/voice` max **150**/day, `/inspect` max **100** Bedrock calls/day, then **429** with a friendly message. Raise them on recording day by editing `VOICE_DAILY_LIMIT` / `INSPECT_DAILY_LIMIT` in `template.yaml` (`StartVoiceFunction` / `InspectFunction`) and deploying. Live: the counter went to 1 after a smoke test.
  - **Audio size check:** `/voice` does a `head_object` first and refuses clips over **300 KB** or empty (400) before Transcribe runs (Transcribe bills per minute; a 4-hour file would cost about $5). Live: a 400 KB upload → 400; `tamil.m4a` (67 KB) → tomato ₹30/kg as before.
  - **Fake-price flooding:** `POST /prices` stores `src` = a 12-character SHA-256 hash of the caller's IP (API Gateway `sourceIp`, can't be set by a header; the raw IP is never stored). `pricing.pick_prices()` counts **at most 3 stalls per `src`**, so a script inventing 50 stalls counts as 3. It's 3, not 1, because real vendors can share a mobile network IP. Rows without `src` (older rows) are not capped. **`seed.py` now writes its PRICE rows straight to DynamoDB** with `src = seed-<stall>` and recomputes the bands with `backend/lib/pricing.py` (via the API, its 6 stalls from one laptop would count as 3). Still no vendor login: say so in the writeup.
  - **Unsure expiry dates aren't published:** in `/inspect` packaged mode, a date read with `confidence` < **0.6** is stored as `unsureExpDate` only; `expDate` is empty, nearExpiry/expired are false, and the label is "Expiry date unclear: check the label". So a misread can't put "Expired: do not sell" on an honest stall.
  - **Photo/item mismatch:** produce mode compares the typed item with the model's `item` (lenient: shared words like "cherry tomato" vs "tomato", synonyms like eggplant=brinjal and cilantro=coriander, generic answers like "vegetables" and non-English names all count as a match). On a clear mismatch it returns **409** and writes nothing; the vendor page asks "This photo looks like Onion, not Tomato. Which is it?" → [Use Onion] / [Keep Tomato] (`confirmMismatch: true`). The model reply is cached in S3 `results/<image-id>-<mode>.json`, so the second request makes **no second Bedrock call** (InspectFunction now has S3 CRUD for this).
  - Frontend: `common.js` `api()` errors now carry `.status` and `.data`; `vendor.html` has a new `#photoAsk` box; `vendor.js` has `inspect()` + `askMismatch()`.
  - **Recording-day checklist (unchanged, but important):** data is per IST day, so run `py -3.12 scripts/seed.py` first and don't record near midnight. Use `fog_demo.py on` / `off` for the fog scene.
  - Not done: an iPhone Safari test (voice mp4 + photo).

- **Frontend redeployed by Member A (Dec 19, ~9:35 PM IST)** from `main` at `8bcc04d`, which includes B's polish commits (design system, Public Sans font, Lucide icons, polished board + vendor pages, new `index.html` landing page). These had been pushed but not deployed (Amplify's last deploy was 5:46 PM). The live landing, board and vendor pages load with no console errors; the hardening (photo-mismatch question, 409/429 handling) survived B's rewrite. Backend unchanged since the hardening deploy. **B: your row and status log entry for step 5 are still to do.**

- **Part 3 step 1 DONE, deployed and live-tested (Member A, Dec 20, ~2 PM IST).** `sam build && sam deploy` + `deploy_frontend.py`. Live test: subscribed on the board, confirmed the AWS email, `clearance_demo.py on` → "clearance is open" email arrived, vendor Flash clear posted → board banner + crate and the deal email arrived. Schedule `StartClearanceFunctionAt4pmIst` ENABLED. SNS email works, so the 45-minute fallback was not needed; SNS can go in the video, diagram and README.
  - Build notes: Built as the "Next: Part 3" plan below says. All offline suites pass: clearance 22, voice 24, pricing 19, fog 12, inspect 19. `sam validate --lint` OK.
  - Backend: `backend/lib/notify.py` (SNS publish with the `marketId` message attribute; ASCII subject; a failed publish returns False and never breaks the request), `handlers/start_clearance.py`, `handlers/clearance.py`, `handlers/subscribe.py`; `lib/quota.py` caps `clearance` 50/day and `subscribe` 20/day. `template.yaml`: `ClearanceTopic`, `StartClearanceFunction` (ScheduleV2 `cron(0 16 * * ? *)` Asia/Kolkata, no route), `ClearanceFunction` (`POST /clearance`), `SubscribeFunction` (`POST /subscribe`, `sns:Subscribe` on the topic only); outputs `StartClearanceFunctionName`, `ClearanceTopicArn`. `BOARD_URL` env = the Amplify board URL (used in emails).
  - Behaviour: startClearance emails subscribers only when the market actually switches to CLEARANCE (not twice a day). `{"mode": "NORMAL"}` also **deletes today's CLEAR# crates**. `/clearance` returns `{ok, crate, notified}`: 409 when not CLEARANCE, 400 `{expired: true}` for an expired badge, 429 over the cap; the crate is saved even if SNS fails (`notified: false`). `/subscribe` returns `{ok}` only, 404 for an unknown market, 400 if the email already has a subscription for another market (SNS refuses a different filter policy).
  - Frontend: vendor "⚡ Flash clear" card (`#flashCard`, top of the speak screen, only when the board `mode` is CLEARANCE, re-checked every 60 s): item + chips, qty, unit, 20% / 30% chips, price prefilled from today's median × (1 − discount) and editable; `flash` key in `LANGS`. Board "Get evening deals by email" bar (`#subForm`) at the top of the main column, above the price list (moved out of the right rail so phones see it without scrolling).
  - Demo switch: `py -3.12 scripts/clearance_demo.py on` (`--no-email` to skip the email) / `off`. Offline tests: `py -3.12 scripts/test_clearance.py`.

- **Part 3 step 2 DONE (Member A, Dec 20, ~2 PM IST): `docs/architecture.png`** (3200x1800) + editable `docs/architecture.svg`, drawn by `scripts/make_architecture.py` (plain boxes, **no AWS Architecture Icons, so nothing to credit**), PNG rendered with headless Chrome (command in the script's docstring). Shows only what is deployed (checked with `aws lambda list-functions`): phones → Amplify + API Gateway (throttled, daily caps) → 8 API Lambdas + 2 scheduled (startClearance 16:00 IST, refreshFog every 15 min) → S3, Transcribe, Bedrock (Claude Haiku 4.5), DynamoDB, SNS → shopper inbox; Open-Meteo outside AWS; SAM, CloudWatch Logs, IAM roles, region ap-southeast-2 in the footer. Use it in the README and the 2:40 video shot. **Next: Part 3 steps 3-5** (README, QR code, video, writeup, submit by 8 PM).

- **Part 3 step 3 README + QR (Member A, Dec 20, ~2:30 PM IST), not committed yet.**
  - QR: `scripts/make_qr.py` (local, `segno` BSD-3, `py -3.12 -m pip install --user segno`) → `frontend/assets/qr-demo.png` (784 px) + `qr-demo.svg`, opens `https://main.ddxuc9nlh3jja.amplifyapp.com/board.html?market=demo`, error correction Q. **Scan it with a phone before recording.** Shown on the landing page (`#gateQr`, hidden for markets other than demo) and in the README. The landing page's "Built on AWS" line now includes SNS. **Frontend must be redeployed** (`deploy_frontend.py`) for the QR to show live.
  - README rewritten: pitch, live links, QR, problem + personas, features, **system architecture** (diagram, components table, Lambda table, price flow, data model, safety/cost guards), API, repo layout, run-it-yourself, honest limits, AI tools, team, credits (segno + Open-Meteo CC BY 4.0 added). **Still to add:** screenshots (placeholder comment in README) and team member names.

- **Repo check (Member A, Dec 20, ~2:45 PM IST), section 11:** repo is **public** (anonymous GitHub API 200). Scanned all 30 commits: no AWS access keys/secrets, private keys, tokens, `.env`/`.csv`/`.pem` files or real email addresses (only test ones like `arjun@example.com`); `samconfig.toml` has no secrets. The AWS account ID appears in CONTEXT.md (old test bucket name); account IDs are not secret, left as is. Old test bucket deleted.

### Next: Part 2 step 5 (Member B, UI polish), as of Dec 19, ~5:10 PM IST (updated 5:50 PM)
Steps 1-4 are done + pushed (C still owes the near-expiry packet photo test; it needs no code). Feature freeze 11 PM Sat. **B: the hardening commit above changed `frontend/js/common.js`, `frontend/js/vendor.js` and `frontend/vendor.html`, so run `git pull` before editing them.** Then:
1. Hand the phone to someone outside the team: open https://main.ddxuc9nlh3jja.amplifyapp.com/vendor.html, ask them to save a price by voice and run a 📷 freshness check, **without help**. Note every place they hesitate.
2. Fix only what confused them, in `frontend/` (vanilla JS, `el()` helper, no innerHTML). Check `board.html?market=demo` on a phone too (fog banner, badge chips, "Packaged goods checked").
3. Re-deploy: `py -3.12 scripts/deploy_frontend.py` (manual deploy; a git push alone does NOT update the site).
4. Ideas if time: a small `index.html` landing page so the bare Amplify URL isn't a 404 (Part 3 lists it too), and larger text on the board for outdoor reading.

Older setup notes for A (done unless marked):

1. ~~Create `member-b` / `member-c`~~ (done). Invite them on GitHub if not done, send the 12.2 handover message.
2. (Optional) Hindi Transcribe test, then delete the test bucket.
3. ~~Check laptop tools~~ (done): `git --version`, `python --version`, `aws --version`, `sam --version`, `aws sts get-caller-identity`.
4. ~~**Part 1 step 2:**~~ (done, see status log): `template.yaml` (SAM) with the DynamoDB table `MandiPulse`, the S3 bucket (CORS), the HTTP API, a first `getBoard` Lambda, and `TEXT_MODEL_ID=amazon.nova-lite-v1:0` as an env var. `sam build && sam deploy --guided` (stack `mandipulse`, region `ap-southeast-2`). Done when `GET /board/demo` returns JSON from the live API URL.
5. Hand over: you commit + push step 2, then the next person pulls, does step 3, and commits + pushes it themselves. One step at a time, no parallel work.

### Next: Part 3 (Sun Dec 20), as of 1:25 PM IST
**Status check (Dec 20, 1:25 PM IST, read-only review of `main` at `7fdb2d5`):** Parts 1-2 are built, deployed and live-tested. **Not built yet:** clearance + SNS (no `/clearance`, `/subscribe`, SNS topic or 4 PM schedule in `template.yaml`; the board only has an unused clearance section), `docs/architecture.png`, QR code, full README. **DECISION (Dec 20, 1:20 PM IST, Member A):** build clearance + SNS today even though the Part 2 feature freeze has passed, because the official cutoff is midnight IST. Keep the 8 PM internal target for everything else. Do these in order, one at a time.

**1. Clearance + SNS email (Part 3 step 1).** Follow sections 4, 5 and 7 (names below are final):
- `template.yaml`:
  - `ClearanceTopic` (`AWS::SNS::Topic`). Every message carries a `marketId` message attribute.
  - `StartClearanceFunction` → `backend/handlers/start_clearance.py`. EventBridge **ScheduleV2** `cron(0 16 * * ? *)` with `ScheduleExpressionTimezone: Asia/Kolkata` (4:00 PM IST), env `MARKET_IDS=demo` + `TOPIC_ARN`. Writes today's `MODE` row `{mode: "CLEARANCE", startedAt}` and publishes "Evening clearance is open at <market name>" to the topic. A direct invoke with `{"marketId": "demo", "mode": "NORMAL"}` switches it back. **No public route** (same reason as the fog override). The MODE row is per day, so the next day starts NORMAL by itself. Add the stack output `StartClearanceFunctionName`.
  - `ClearanceFunction` → `backend/handlers/clearance.py`, `POST /clearance` `{marketId, stallId, item, qty, unit, price, discountPct}`. Validate like `submit_price.py` (reuse its `clean_id` / `to_number` / `UNITS`; `discountPct` 1-90; price > 0). **409** if today's MODE isn't CLEARANCE. **Refuse an item whose `BADGE#<stallId>#<item>` is `expired`** (section 6.3: expired items never appear in clearance); copy the badge label into `badge`. Write `CLEAR#<stallId>#<item>` (a new post overwrites it). Publish to SNS: "⚡ <item>: <qty> <unit> at ₹<price> (<d>% off), stall <stallId>. Live board: <Amplify board URL>". Policies: DynamoDBCrud + `SNSPublishMessagePolicy`.
  - `SubscribeFunction` → `backend/handlers/subscribe.py`, `POST /subscribe` `{marketId, email}`. Check the email format, call `sns.subscribe(Protocol="email", Endpoint=email, Attributes={"FilterPolicy": json.dumps({"marketId": [marketId]})}, ReturnSubscriptionArn=True)`, then write `MARKET#<marketId>` / `SUB#<email>` `{email, createdAt}`. Never log or return the email. Policies: DynamoDBCrud + `sns:Subscribe` on the topic.
  - `lib/quota.py`: add caps `clearance` (50/day) and `subscribe` (20/day, so nobody can use our API to spam confirmation emails to strangers), returning 429 like `/voice`.
- Frontend (vanilla JS, `el()`, no innerHTML):
  - `vendor.html` / `vendor.js`: a "⚡ Flash clear" card, **shown only when the board's `mode` is `CLEARANCE`** (vendor.js already loads `/board`; re-check every 60 s). Fields: item, qty, unit, discount chips 20% / 30%, and a price prefilled from today's median × (1 − discount) that the vendor can edit. Calls `POST /clearance`. Label it in English + the vendor's language (add a `flash` key to `LANGS`).
  - `board.html` / `board.js`: a rail box "Get evening deals by email" (email + button → `POST /subscribe` → "Check your inbox and tap Confirm"). The clearance banner and section already exist in `board.js` (`renderClearance`); check they show once a crate is posted.
- `scripts/clearance_demo.py on|off` (direct Lambda invoke, copy `fog_demo.py`) and `scripts/test_clearance.py` (offline tests: MODE check, expired refusal, validation, SNS publish with the `marketId` attribute, quota).
- Deploy: `sam build && sam deploy`, then `py -3.12 scripts/deploy_frontend.py`.
- Test: subscribe your own email on the board → click **Confirm subscription** in the AWS email (SNS sends nothing until you confirm, so do this before recording) → `clearance_demo.py on` → vendor page "Flash clear" tomato 30% off → board shows the banner and crate within 20 s, and the email arrives → an expired item is refused → `clearance_demo.py off`.
- Cost: SNS email is free for the first 1,000 a month and these Lambdas fit the free tier.
- **Fallback (45-minute rule):** if SNS email doesn't work, ship clearance without SNS (board + vendor button only), and keep SNS out of the video, diagram and README.

**2. `docs/architecture.png` (Part 3 step 2).** Draw only what is deployed: phones → Amplify → API Gateway HTTP API (throttled) → Lambdas getBoard, getUploadUrl, startVoice, getVoice, submitPrice, inspect, refreshFog (+ clearance, subscribe, startClearance once step 1 is live) → S3 (audio, images), Transcribe (batch ta-IN/hi-IN/te-IN/en-IN), Bedrock (**Claude Haiku 4.5** for text and vision), DynamoDB `MandiPulse`; EventBridge Scheduler (every 15 min → refreshFog → Open-Meteo; 4 PM IST → startClearance → SNS email); CloudWatch Logs; SAM; region ap-southeast-2. If you use the official AWS Architecture Icons (draw.io / diagrams.net has them), credit them in the README.

**3. Other gaps before recording:**
- Near-expiry badge with a **real** packet that expires in 0-2 days (Part 2 "done when", never tested). Don't fake dates.
- QR code for `https://main.ddxuc9nlh3jja.amplifyapp.com/board.html?market=demo` (section 7 `assets/qr-demo.png`). If there's no QR, the video must not say "scan the QR". Credit the QR tool or library if one is used.
- README (section 9 Part 3 step 3 + section 11): pitch, live link, screenshots, diagram, AWS services table, setup, AI coding tools used, credits, "no vendor login yet".
- Sections 3 and 6.3 above still say Nova Lite / Haiku 5.5 / Sonnet 5.5. **The deployed model is Claude Haiku 4.5** for both jobs (see Setup results). Say Haiku 4.5 in the video and writeup.
- Recording day: `py -3.12 scripts/seed.py`, retake both photo checks (badges are per day), `fog_demo.py off` before and after. Record on the Android phone (iPhone is untested).
- Video: follow section 10. Show the 2:20-2:40 clearance + email scene only if step 1 passed its test; otherwise cut it and keep the video at 3:00 or under. A full timed script is in the project chat ("MandiPulse demo video script and readiness").
- Every member: verify student status on AWS Builder Center. Submit on the official form.
