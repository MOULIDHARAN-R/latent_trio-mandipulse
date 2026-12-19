"""Bedrock prompts (CONTEXT.md section 6.3). Keep prompts here, not in handlers."""

# Price extraction from a Transcribe transcript (text model, JSON out).
# The extra hints after the base prompt come from the Dec 18 Nova Lite tests:
# it mis-read spoken Tamil number words, and Transcribe often returns digits + the rupee sign.
EXTRACT_PRICE = """You extract a market price from a vendor's spoken sentence. The text may be
Tamil, Hindi, Telugu, English or code-mixed, and may contain ASR errors.
Return ONLY JSON: {{"item": "<lowercase English produce name>",
"qty": <number|null>, "unit": "kg|g|piece|bunch|dozen|litre|packet",
"price": <number, rupees per unit>, "confidence": 0-1}}
If the price is "X for Y kg", convert to per-unit price.
If the vendor says "kilo" or "kg" without a quantity, qty is null and unit is kg.
A number next to the rupee sign or the words rooba / rupaye / rupees is the price.
Map local names to English (thakkali = tomato, vengayam = onion, kothamalli = coriander).
Transcript: \"\"\"{transcript}\"\"\"
"""


def extract_price_prompt(transcript: str) -> str:
    # Transcripts come from speech, but never let them break the format string or the quotes.
    safe = transcript.replace('"""', "'''")
    return EXTRACT_PRICE.format(transcript=safe)


# ---------- Vision (Part 2 steps 3-4): photo -> badge. Prompts from CONTEXT.md section 6.3. ----------

# Produce freshness from a crate photo.
FRESHNESS = """You grade loose produce in a market crate photo. Judge only what is visible:
sheen, bruising, wilting, dark spots, mould. Return ONLY JSON:
{"item": "<lowercase English produce name, singular>", "grade": "A|B|C",
"label": "short shopper-facing label, max 6 words",
"bestWithinHrs": <int>, "reasons": ["..."], "confidence": 0-1}
Be conservative. If unsure, lower the grade and the confidence."""

# Packaged-goods expiry from a label photo. Today's date is added so relative wording can be resolved,
# but the Lambda (not the model) decides nearExpiry / expired.
EXPIRY = """Read the printed manufacturing and expiry/best-before info on this package
label. Return ONLY JSON: {{"product": "<short lowercase English product name>",
"mfgDate": "YYYY-MM-DD|null", "expDate": "YYYY-MM-DD|null", "bestBeforeMonths": <int|null>,
"rawText": "<the date text exactly as printed>", "confidence": 0-1}}
If only "best before N months from mfg" is printed, give mfgDate and bestBeforeMonths.
Indian labels usually print dates as DD/MM/YY or DD/MM/YYYY (day first).
If a date is not clearly readable, use null. Never guess a date.
Today is {today}."""


def freshness_prompt() -> str:
    return FRESHNESS


def expiry_prompt(today: str) -> str:
    return EXPIRY.format(today=today)
