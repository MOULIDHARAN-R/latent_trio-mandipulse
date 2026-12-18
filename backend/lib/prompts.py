"""Bedrock prompts (CONTEXT.md section 6.3). Vision prompts are added in Part 2."""

PRICE_PROMPT = '''You extract a market price from a vendor's spoken sentence. The text may be
Tamil, Hindi, Telugu, English or code-mixed, and may contain ASR errors.
Return ONLY JSON: {"item": "<lowercase English produce name>",
"qty": <number|null>, "unit": "kg|g|piece|bunch|dozen|litre|packet",
"price": <number, rupees per unit>, "confidence": 0-1}
If the price is "X for Y kg", convert to per-unit price.
Transcript: """__TRANSCRIPT__"""'''


def price_prompt(transcript: str) -> str:
    # .replace instead of .format, because the prompt itself contains { }
    return PRICE_PROMPT.replace("__TRANSCRIPT__", transcript)
