"""End-to-end test of the voice API (Part 1 step 3). Uses only the Python standard library.

Usage:
    python scripts/test_voice.py <API_URL> <audio file> [lang]

Example:
    python scripts/test_voice.py https://qlerd8uuwl.execute-api.ap-southeast-2.amazonaws.com tomato_ta.m4a ta

It does what vendor.html will do: /upload-url -> PUT the clip to S3 -> /voice -> poll /voice/{jobId}.
"""
import json
import mimetypes
import sys
import time
import urllib.request

TYPES = {".webm": "audio/webm", ".ogg": "audio/ogg", ".m4a": "audio/mp4", ".mp4": "audio/mp4",
         ".mp3": "audio/mpeg", ".wav": "audio/wav", ".flac": "audio/flac"}


def call(method, url, body=None, headers=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    h = headers or ({"content-type": "application/json"} if body is not None else {})
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    with urllib.request.urlopen(req) as r:
        text = r.read().decode()
        return json.loads(text) if text else {}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)
    api, path = sys.argv[1].rstrip("/"), sys.argv[2]
    lang = sys.argv[3] if len(sys.argv) > 3 else "ta"
    ext = "." + path.rsplit(".", 1)[-1].lower()
    ctype = TYPES.get(ext) or mimetypes.guess_type(path)[0]

    up = call("POST", f"{api}/upload-url", {"kind": "audio", "contentType": ctype})
    print("1. upload-url ->", up["key"])

    with open(path, "rb") as f:
        call("PUT", up["url"], raw=f.read(), headers={"Content-Type": ctype})
    print("2. uploaded to S3")

    job = call("POST", f"{api}/voice",
               {"marketId": "demo", "stallId": "stall-test", "lang": lang, "audioKey": up["key"]})
    print("3. voice ->", job)

    for _ in range(40):  # up to ~2 minutes
        time.sleep(3)
        res = call("GET", f"{api}/voice/{job['jobId']}")
        print("4. status:", res["status"])
        if res["status"] != "IN_PROGRESS":
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return
    print("Timed out waiting for Transcribe")


if __name__ == "__main__":
    main()
