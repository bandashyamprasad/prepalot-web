"""Puts a finished app bundle on a closed testing track and sends it for review.
Use: python3 apps/play/release.py <package> <aab> <version code> <code on the track now> <notes>
(ACCESS_TOKEN in the environment). It stops without saving if anything is not as expected."""
import json, os, sys, urllib.request, urllib.error

pkg, aab, code, current, notes = sys.argv[1:6]
TRACK, LANG = "alpha", "en-GB"
API = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{pkg}/edits"
UP = API.replace("/androidpublisher/v3", "/upload/androidpublisher/v3")

def call(method, url, data=None, ctype="application/json"):
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + os.environ["ACCESS_TOKEN"], "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            body = r.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"Google answered {e.code} for {method} {url.split('/edits')[1]}: {e.read().decode(errors='replace')}")

edit = call("POST", API, b"{}")["id"]
track = call("GET", f"{API}/{edit}/tracks/{TRACK}")
codes = [c for r in track.get("releases", []) for c in r.get("versionCodes", [])]
print("on the track now:", codes)
if codes != [current]:
    sys.exit(f"Expected only {current} on the track. Nothing changed.")
with open(aab, "rb") as fh:
    got = call("POST", f"{UP}/{edit}/bundles?uploadType=media", fh.read(), "application/octet-stream")
if str(got.get("versionCode")) != code:
    sys.exit(f"Bundle has version code {got.get('versionCode')}, expected {code}. Nothing saved.")
call("PUT", f"{API}/{edit}/tracks/{TRACK}", json.dumps({"track": TRACK, "releases": [{
    "versionCodes": [code], "status": "completed",
    "releaseNotes": [{"language": LANG, "text": notes}]}]}).encode())
call("POST", f"{API}/{edit}:commit")
print("sent for review:", pkg, code)
