"""Puts a finished app bundle on a closed testing track and sends it for review.
Use: python3 apps/play/release.py <package> <aab> <version code> <code on the track now> <notes>
(ACCESS_TOKEN in the environment). It stops without saving if anything is not as expected.
TRACK=internal only saves an unreleased draft there (nothing rolled out, nothing sent for review), so
Play makes its signed copy of the app for a phone test. A bundle already on Play is used again."""
import hashlib, json, os, sys, urllib.request, urllib.error

pkg, aab, code, current, notes = sys.argv[1:6]
TRACK, LANG = os.environ.get("TRACK") or "alpha", "en-GB"
DRAFT = TRACK == "internal"
if TRACK not in ("alpha", "internal"):
    sys.exit("TRACK must be alpha or internal.")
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
if DRAFT:
    if any(r.get("status") != "draft" for r in track.get("releases", [])):
        sys.exit("The internal track has a release that was rolled out. Nothing changed.")
elif codes != [current]:
    sys.exit(f"Expected only {current} on the track. Nothing changed.")
with open(aab, "rb") as fh:
    data = fh.read()
have = {str(b["versionCode"]): b.get("sha256") for b in call("GET", f"{API}/{edit}/bundles").get("bundles", [])}
if code in have:
    if have[code] != hashlib.sha256(data).hexdigest():
        sys.exit(f"Play already has another file as version code {code}. Nothing saved.")
    print("bundle already on Play:", code)
else:
    got = call("POST", f"{UP}/{edit}/bundles?uploadType=media", data, "application/octet-stream")
    if str(got.get("versionCode")) != code:
        sys.exit(f"Bundle has version code {got.get('versionCode')}, expected {code}. Nothing saved.")
call("PUT", f"{API}/{edit}/tracks/{TRACK}", json.dumps({"track": TRACK, "releases": [{
    "versionCodes": [code], "status": "draft" if DRAFT else "completed",
    "releaseNotes": [{"language": LANG, "text": notes}]}]}).encode())
if DRAFT:
    # Never cancel a review that is running. Google does not allow holding changes back here, so anything
    # saved but not yet sent in Publishing overview goes too: look there before running this.
    call("POST", f"{API}/{edit}:commit?changesInReviewBehavior=ERROR_IF_IN_REVIEW")
    print("saved as an unreleased draft:", pkg, code)
else:
    call("POST", f"{API}/{edit}:commit")
    print("sent for review:", pkg, code)
