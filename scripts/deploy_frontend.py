"""Deploy frontend/ to AWS Amplify Hosting with a manual (zip) deploy (Part 1 step 7).

    py -3.12 scripts/deploy_frontend.py        # first run creates the app; later runs redeploy

Manual deploys do NOT update when you push to GitHub: run this again after every frontend change.
No build step, no env vars (the API URL is in frontend/js/config.js). Uses your own `aws configure`
login, region ap-southeast-2. No keys in this file. Needs boto3 (py -3.12 -m pip install --user boto3).
"""
import io
import os
import sys
import time
import urllib.request
import zipfile

import boto3

REGION = "ap-southeast-2"
APP_NAME = "mandipulse"
BRANCH = "main"
FRONTEND = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend")


def build_zip() -> bytes:
    """Zip the CONTENTS of frontend/ (vendor.html at the top), with forward-slash paths."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(FRONTEND):
            for name in files:
                if name.startswith(".") or name == "Thumbs.db":
                    continue
                path = os.path.join(root, name)
                z.write(path, os.path.relpath(path, FRONTEND).replace(os.sep, "/"))
        print("zip contents:", ", ".join(sorted(z.namelist())))
    return buf.getvalue()


def get_or_create_app(amp):
    for app in amp.list_apps(maxResults=100)["apps"]:
        if app["name"] == APP_NAME:
            return app
    print(f"creating Amplify app '{APP_NAME}' ...")
    return amp.create_app(name=APP_NAME, platform="WEB",
                          description="MandiPulse static frontend (manual deploy)")["app"]


def ensure_branch(amp, app_id):
    try:
        amp.get_branch(appId=app_id, branchName=BRANCH)
    except amp.exceptions.NotFoundException:
        amp.create_branch(appId=app_id, branchName=BRANCH, stage="PRODUCTION")


def main():
    amp = boto3.client("amplify", region_name=REGION)
    app = get_or_create_app(amp)
    app_id = app["appId"]
    ensure_branch(amp, app_id)

    data = build_zip()
    dep = amp.create_deployment(appId=app_id, branchName=BRANCH)
    req = urllib.request.Request(dep["zipUploadUrl"], data=data, method="PUT",
                                 headers={"Content-Type": "application/zip"})
    with urllib.request.urlopen(req, timeout=60) as r:
        print("zip upload:", r.status)
    job_id = amp.start_deployment(appId=app_id, branchName=BRANCH, jobId=dep["jobId"])["jobSummary"]["jobId"]

    for _ in range(60):
        status = amp.get_job(appId=app_id, branchName=BRANCH, jobId=job_id)["job"]["summary"]["status"]
        if status in ("SUCCEED", "FAILED", "CANCELLED"):
            break
        time.sleep(3)
    print("deploy status:", status)

    url = f"https://{BRANCH}.{app['defaultDomain']}"
    print(f"\nvendor page: {url}/vendor.html\nboard page:  {url}/board.html?market=demo")
    return 0 if status == "SUCCEED" else 1


if __name__ == "__main__":
    sys.exit(main())
