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
