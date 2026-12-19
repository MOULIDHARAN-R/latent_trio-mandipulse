"""Small request helpers shared by the HTTP API handlers."""
import base64
import json


def parse_body(event) -> dict:
    """Parse the JSON body of an HTTP API (payload v2) event. Returns {} if missing.

    Raises ValueError if the body is not a JSON object.
    """
    raw = event.get("body")
    if not raw:
        return {}
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("body must be a JSON object")
    return data
