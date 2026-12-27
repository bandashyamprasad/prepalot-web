# When do the keys, addresses and certificates the apps depend on run out? Prints names and days only, because this log is public.
# Opens a GitHub issue (which mails the owner) when something has 30 days or less, or no longer works. Used by apps-expiry-check.yml.
import datetime as dt, json, os, re, socket, ssl, urllib.error, urllib.request
E = os.environ.get
now = dt.datetime.now(dt.timezone.utc)
WARN = 30
rows = []  # (name, days or None, note, what to do)

def get(url, headers=None):
    r = urllib.request.Request(url, headers={"User-Agent": "expiry-check", **(headers or {})})
    try:
        with urllib.request.urlopen(r, timeout=40) as x: return x.status, dict((k.lower(), v) for k, v in x.headers.items()), x.read().decode("utf8", "replace")
    except urllib.error.HTTPError as e: return e.code, {k.lower(): v for k, v in e.headers.items()}, ""
    except Exception as e: return 0, {}, type(e).__name__

def days(t): return (t - now).days
def when(s): return dt.datetime.fromisoformat(re.sub(r"\.\d+", "", s.strip().replace(" UTC", "+00:00").replace("Z", "+00:00")).replace(" +", "+"))
README = "Steps: apps/README.md in prepalot-web, \"When a key runs out\"."

# GitHub tokens: GitHub names the last day in every answer. No such line means the token never runs out.
def github(name, token, repos):
    if not token: return rows.append((name, None, "not set", ""))
    for repo in repos:
        s, h, _ = get("https://api.github.com/repos/bandashyamprasad/" + repo, {"Authorization": "Bearer " + token})
        if s == 401: return rows.append((name, -1, "refused", README))
        if s != 200: rows.append((name + " for " + repo, -1 if s in (403, 404) else None, "answer %s" % s, README))
    e = h.get("github-authentication-token-expiration")
    rows.append((name, days(when(e)) if e else None, "" if e else "never runs out", README))
github("APPS_REPO_TOKEN", E("APPS_REPO_TOKEN"), ["pinakl.in", "mantra-helper", "market-replay", "ride-tracker", "label-reader", "kaalavartha"])
github("PRIVATE_REPO_TOKEN", E("PRIVATE_REPO_TOKEN"), ["prepalot"])

# Cloudflare tokens, made by a person or by the account
for name in ("CLOUDFLARE_API_TOKEN", "APPS_CLOUDFLARE_API_TOKEN", "INGRESENSE_CLOUDFLARE_API_TOKEN"):
    t = E(name)
    if not t: rows.append((name, None, "not set", "")); continue
    for url in ("https://api.cloudflare.com/client/v4/user/tokens/verify", "https://api.cloudflare.com/client/v4/accounts/%s/tokens/verify" % E("CLOUDFLARE_ACCOUNT_ID", "")):
        s, _, b = get(url, {"Authorization": "Bearer " + t})
        if s == 200:
            r = json.loads(b)["result"]; x = r.get("expires_on")
            rows.append((name, days(when(x)) if x else None, r.get("status", "") + ("" if x else ", never runs out"), README)); break
    else: rows.append((name, -1 if s in (400, 401, 403) else None, "answer %s" % s, README))

# Supabase keys give no date, so only whether they still work
for name, ref in (("CRUIXO_SUPABASE_ACCESS_TOKEN", "mwmmhqzjowdpvguohgea"), ("SUPABASE_OLD_READ_TOKEN", "spmzsdvdtxmfklzdcmuz")):
    if E(name):
        s, _, _ = get("https://api.supabase.com/v1/projects/" + ref, {"Authorization": "Bearer " + E(name)})
        rows.append((name, -1 if s == 401 else None, "works" if s == 200 else "answer %s" % s, README))

# Fixed dates nobody can ask for
rows.append(("CRUIXO_ESRI_API_KEY (satellite pictures)", days(dt.datetime(2027, 3, 21, tzinfo=dt.timezone.utc)), "", "Make a new Esri key, put it in the secret, run the Cruixo deploy. ride-tracker docs/MAINTENANCE.md. Then change the date in apps/expiry/check.py."))

# The two addresses, from the .in registry
for d in ("pinakl.in", "prepalot.in"):
    s, _, b = get("https://rdap.nixiregistry.in/rdap/domain/" + d, {"Accept": "application/rdap+json"})
    x = next((e["eventDate"] for e in json.loads(b).get("events", []) if e.get("eventAction") == "expiration"), "") if s == 200 else ""
    rows.append(("Address " + d, days(when(x)) if x else None, "" if x else "registry answer %s" % s, "Renew it where it was bought, and switch on automatic renewal there."))

# Certificates: Cloudflare renews them by itself, so few days left means that stopped working
for h in ("pinakl.in", "cruixo.pinakl.in", "morcket.pinakl.in", "ingresense.pinakl.in", "swarashuddhi.pinakl.in", "kaalavartha.pinakl.in", "kaalavartha-live.pinakl.in", "routes.pinakl.in", "prepalot.in"):
    try:
        with socket.create_connection((h, 443), 15) as c, ssl.create_default_context().wrap_socket(c, server_hostname=h) as w:
            n = days(dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(w.getpeercert()["notAfter"]), dt.timezone.utc))
        rows.append(("Certificate " + h, None if n > 7 else n, "%d days, renews by itself" % n, "Cloudflare dashboard, SSL/TLS, Edge Certificates."))
    except Exception as e: rows.append(("Certificate " + h, None, "could not look: " + type(e).__name__, ""))

R, T = E("REPO"), E("GH_TOKEN")
def api(method, path, body=None):
    q = urllib.request.Request("https://api.github.com/repos/%s/%s" % (R, path), method=method, data=json.dumps(body).encode() if body else None, headers={"Authorization": "Bearer " + T, "User-Agent": "expiry-check"})
    return json.load(urllib.request.urlopen(q, timeout=40))
mine = {i["title"]: i for i in api("GET", "issues?state=open&labels=expiry-check&per_page=100")} if R and T else {}
for name, n, note, do in rows:
    print("%-48s %s" % (name, " ".join(x for x in ("" if n is None else "does not work" if n < 0 else "%d days" % n, note) if x)))
    title = "Runs out soon: " + name
    if n is not None and n <= WARN and title not in mine and R and T:
        api("POST", "issues", {"title": title, "body": ("It no longer works. " if n < 0 else "About %d days left. " % n) + do, "labels": ["expiry-check"], "assignees": ["bandashyamprasad"]})
    if title in mine and (n is None and not note.startswith(("answer", "registry", "could not", "not set")) or n is not None and n > WARN): api("PATCH", "issues/%d" % mine[title]["number"], {"state": "closed"})
