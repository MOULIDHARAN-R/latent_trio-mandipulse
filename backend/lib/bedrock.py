"""Bedrock helpers: call a model through the Converse API and parse JSON output.

The model is chosen by environment variables (TEXT_MODEL_ID / VISION_MODEL_ID), so it can be
switched in template.yaml without touching code (CONTEXT.md section 3).
"""
import json
import os
import re

import boto3

from lib.prompts import extract_price_prompt

VALID_UNITS = {"kg", "g", "piece", "bunch", "dozen", "litre", "packet"}
UNIT_ALIASES = {
    "kilo": "kg", "kilos": "kg", "kgs": "kg", "kilogram": "kg", "kilograms": "kg",
    "gram": "g", "grams": "g", "gm": "g", "gms": "g",
    "pieces": "piece", "pc": "piece", "pcs": "piece", "nos": "piece", "each": "piece",
    "bunches": "bunch", "kattu": "bunch",
    "dozens": "dozen",
    "liter": "litre", "liters": "litre", "litres": "litre", "l": "litre", "ltr": "litre",
    "packets": "packet", "pack": "packet", "packs": "packet",
}

_client = None


def client():
    """Bedrock runtime client (created once per Lambda container)."""
    global _client
    if _client is None:
        _client = boto3.client("bedrock-runtime")
    return _client


def parse_json_text(text: str) -> dict:
    """Parse JSON from a model reply. Tolerates ```json fences and text around the object."""
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("model reply has no JSON object")
        data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("model reply is not a JSON object")
    return data


def invoke_json(model_id: str, prompt: str, max_tokens: int = 300) -> dict:
    """Send one text prompt through the Converse API and return the parsed JSON reply."""
    resp = client().converse(
        modelId=model_id,
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
    )
    parts = resp["output"]["message"]["content"]
    text = "".join(p.get("text", "") for p in parts)
    return parse_json_text(text)


def _num(value):
    """Return a float for a number-like value, else None (bool is not a number here)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", "").replace("₹", "").strip())
        except ValueError:
            return None
    return None


def normalize_extraction(raw: dict):
    """Clean model output into {item, qty, unit, price, confidence}, or None if unusable.

    A price and an item name are the minimum for a useful confirm card.
    """
    item = str(raw.get("item") or "").strip().lower()
    price = _num(raw.get("price"))
    if not item or price is None or price <= 0:
        return None

    qty = _num(raw.get("qty"))
    if qty is not None and qty <= 0:
        qty = None

    unit = str(raw.get("unit") or "").strip().lower()
    unit = UNIT_ALIASES.get(unit, unit)
    if unit not in VALID_UNITS:
        unit = "kg"

    confidence = _num(raw.get("confidence"))
    if confidence is not None:
        confidence = max(0.0, min(1.0, confidence))

    return {
        "item": item,
        "qty": int(qty) if qty is not None and qty == int(qty) else qty,
        "unit": unit,
        "price": int(price) if price == int(price) else round(price, 2),
        "confidence": confidence,
    }


def extract_price(transcript: str):
    """Transcript -> normalized price dict (or None). Raises on Bedrock/transport errors."""
    if not transcript.strip():
        return None
    model_id = os.environ["TEXT_MODEL_ID"]
    raw = invoke_json(model_id, extract_price_prompt(transcript))
    return normalize_extraction(raw)


def invoke_image_json(model_id: str, prompt: str, image_bytes: bytes, image_format: str,
                      max_tokens: int = 400) -> dict:
    """Send one photo + a text prompt through the Converse API and return the parsed JSON reply.

    image_format is "jpeg", "png" or "webp". Keep photos small (the browser resizes to ~1024 px).
    """
    resp = client().converse(
        modelId=model_id,
        messages=[{"role": "user", "content": [
            {"image": {"format": image_format, "source": {"bytes": image_bytes}}},
            {"text": prompt},
        ]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
    )
    parts = resp["output"]["message"]["content"]
    text = "".join(p.get("text", "") for p in parts)
    print(f"vision reply ({model_id}): {text[:500]}")
    return parse_json_text(text)
