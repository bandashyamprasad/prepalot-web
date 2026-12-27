"""Puts store pictures in Google Play as saved changes. Nothing is sent for review.
Use: python3 apps/play/upload.py <package> <folder>   (ACCESS_TOKEN in the environment)
Folder: icon.png, feature.png, phone/*.png (in name order)."""
import json, os, sys, glob, urllib.request, urllib.error

pkg, folder = sys.argv[1], sys.argv[2]
LANG = "en-GB"
API = f"https://androidpublisher.googleapis.com/androidpublisher/v3/applications/{pkg}/edits"
UP = API.replace("/androidpublisher/v3", "/upload/androidpublisher/v3")

def call(method, url, data=None, ctype="application/json"):
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + os.environ["ACCESS_TOKEN"], "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read()
            return r.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")

def must(*a):
    status, body = call(*a)
    if status >= 300:
        sys.exit(f"Google answered {status} for {a[0]} {a[1].split('/edits')[1]}: {body}")
    return body

sets = {"icon": [f"{folder}/icon.png"], "featureGraphic": [f"{folder}/feature.png"],
        "phoneScreenshots": sorted(glob.glob(f"{folder}/phone/*.png"))}
for kind, files in sets.items():
    if not files or not all(os.path.isfile(f) for f in files):
        sys.exit(f"Missing pictures for {kind} in {folder}")

edit = must("POST", API, b"{}")["id"]
for kind, files in sets.items():
    must("DELETE", f"{API}/{edit}/listings/{LANG}/{kind}")
    for f in files:
        with open(f, "rb") as fh:
            must("POST", f"{UP}/{edit}/listings/{LANG}/{kind}?uploadType=media", fh.read(), "image/png")
        print("uploaded", kind, os.path.basename(f))
    got = must("GET", f"{API}/{edit}/listings/{LANG}/{kind}").get("images", [])
    if len(got) != len(files):
        sys.exit(f"{kind}: Google holds {len(got)}, expected {len(files)}. Nothing saved.")

status, body = call("POST", f"{API}/{edit}:commit")
if status >= 300:
    print("first save answered", status, "- trying again without sending for review")
    status, body = call("POST", f"{API}/{edit}:commit?changesNotSentForReview=true")
if status >= 300:
    sys.exit(f"Google answered {status} when saving: {body}")
print("saved for", pkg)
