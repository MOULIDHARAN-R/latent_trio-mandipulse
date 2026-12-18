"""Small Amazon Bedrock helper: send a prompt, get JSON back (Converse API)."""
import json
import os
import re

import boto3

_client = None


def _bedrock():
    global _client
    if _client is None:
        _client = boto3.client("bedrock-runtime")
    return _client


def _first_json_object(text: str) -> dict:
    """Models sometimes wrap JSON in ```json fences or add a sentence; take the first {...}."""
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError(f"No JSON in model output: {text[:200]}")
    return json.loads(match.group(0))


def ask_json(prompt: str, model_id: str | None = None, max_tokens: int = 200) -> dict:
    """Send a text prompt to Bedrock and return the parsed JSON answer.

    Uses TEXT_MODEL_ID (Nova Lite now, Claude Haiku later) unless model_id is given.
    max_tokens is kept small to protect credits.
    """
    resp = _bedrock().converse(
        modelId=model_id or os.environ["TEXT_MODEL_ID"],
        messages=[{"role": "user", "content": [{"text": prompt}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
    )
    parts = resp["output"]["message"]["content"]
    text = "".join(p.get("text", "") for p in parts)
    return _first_json_object(text)
