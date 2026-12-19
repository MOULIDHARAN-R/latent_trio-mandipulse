"""End-to-end test of the live voice pipeline (Part 1 step 3). Standard library only, no AWS keys needed.

    python scripts/smoke_voice.py <ApiUrl> <audio-file> [lang]

Example:
    python scripts/smoke_voice.py https://qlerd8uuwl.execute-api.ap-southeast-2.amazonaws.com tamil.webm ta-IN

Flow: POST /upload-url -> PUT the file to S3 -> POST /voice -> poll GET /voice/{jobId} until done.
Content type is taken from the file extension (webm, ogg, mp4, m4a, mp3, wav, flac).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

TYPES = {".webm": "audio/webm", ".ogg": "audio/ogg", ".mp4": "audio/mp4", ".m4a": "audio/mp4",
         ".mp3": "audio/mpeg", ".wav": "audio/wav", ".flac": "audio/flac"}


def call(method, url, payload=None, headers=None, raw=None):
    data = raw if raw is not None else (json.dumps(payload).encode() if payload is not None else None)
    h = dict(headers or {})
    if payload is not None:
        h["content-type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8")
            return r.status, (json.loads(text) if text else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    api, path = sys.argv[1].rstrip("/"), sys.argv[2]
    lang = sys.argv[3] if len(sys.argv) > 3 else "ta-IN"
    ctype = TYPES.get(os.path.splitext(path)[1].lower())
    if not ctype:
        sys.exit(f"unsupported file type, use one of {sorted(TYPES)}")

    status, up = call("POST", f"{api}/upload-url", {"kind": "audio", "contentType": ctype})
    print("1. /upload-url ->", status, up if status != 200 else up["key"])
    if status != 200:
        sys.exit(1)

    with open(path, "rb") as f:
        status, out = call("PUT", up["url"], headers={"content-type": ctype}, raw=f.read())
    print("2. PUT to S3 ->", status, out or "")
    if status != 200:
        sys.exit(1)

    status, job = call("POST", f"{api}/voice", {"marketId": "demo", "stallId": "stall-1", "lang": lang, "audioKey": up["key"]})
    print("3. /voice ->", status, job)
    if status != 200:
        sys.exit(1)

    started = time.time()
    while time.time() - started < 120:
        status, res = call("GET", f"{api}/voice/{job['jobId']}")
        print(f"4. /voice/{{jobId}} ({int(time.time() - started)}s) -> {status} {res if status != 200 else res['status']}")
        if status == 200 and res["status"] != "IN_PROGRESS":
            print(json.dumps(res, ensure_ascii=False, indent=2))
            return
        time.sleep(3)
    sys.exit("timed out after 120 s")


if __name__ == "__main__":
    main()
