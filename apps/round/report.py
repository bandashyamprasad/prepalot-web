# Runs check.py for the timed job apps-round.yml, keeps the result in status/round.json, and opens one GitHub issue (which mails
# the owner) while something is wrong. The issue is closed when all is well. No key but the run's own token; everything here is public.
# DRY=1 python3 apps/round/report.py shows what it would do and changes nothing.
import base64, datetime as dt, json, os, subprocess, sys, time, urllib.error, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
REPO, TOKEN, DRY = os.environ.get("GITHUB_REPOSITORY", "bandashyamprasad/prepalot-web"), os.environ.get("GH_TOKEN", ""), os.environ.get("DRY") == "1"
TITLE, FILE, OWNER = "Daily look: something needs attention", "status/round.json", "bandashyamprasad"

def api(method, path, data=None):
    h = {"Accept": "application/vnd.github+json", "User-Agent": "apps-daily-round"}
    if TOKEN: h["Authorization"] = "Bearer " + TOKEN
    q = urllib.request.Request("https://api.github.com/repos/%s/%s" % (REPO, path), method=method, headers=h, data=json.dumps(data).encode() if data else None)
    with urllib.request.urlopen(q, timeout=30) as r: return json.loads(r.read() or b"null")

def look():
    r = subprocess.run([sys.executable, os.path.join(HERE, "check.py")], capture_output=True, text=True)
    return parse(r.returncode, r.stdout, r.stderr)
def parse(code, out, err):
    lines = [l for l in out.splitlines() if l.strip()]
    known = [l[7:].split("; ") for l in lines if l.startswith("Known: ")]
    skipped = [l for l in lines if l.startswith("Not checked: ")]
    rest = [l for l in lines if not l.startswith(("Known: ", "Not checked: "))]
    if code not in (0, 1) or not rest: rest, code = ["The check itself broke off: " + ((err.strip().splitlines() or ["no message"])[-1])[:200]], 1
    return {"ok": code == 0, "summary": rest[0] if code == 0 else "%d fault(s)" % len(rest), "faults": rest if code else [], "not_checked": skipped, "known": known[0] if known else []}

def text(res):
    return ("The daily look at the sites and timed jobs found this:\n\n" + "\n".join("- " + f for f in res["faults"]) +
            ("\n\n" + "\n".join(res["not_checked"]) if res["not_checked"] else "") +
            "\n\nYou can show this to Claude in the thread \"Run everything while Shyam travels\". This page closes by itself when all is well again.")

def save(res):
    body = base64.b64encode((json.dumps(res, indent=1, ensure_ascii=False) + "\n").encode()).decode()
    for n in range(4):
        try: sha = api("GET", "contents/" + FILE)["sha"]
        except urllib.error.HTTPError as e:
            if e.code != 404: raise
            sha = None
        try: return api("PUT", "contents/" + FILE, dict({"message": "Daily look result [skip ci]", "content": body}, **({"sha": sha} if sha else {})))
        except urllib.error.HTTPError as e:
            if e.code != 409 or n == 3: raise   # another job wrote to the repository at the same moment
            time.sleep(5)

def tell(res, call=api):
    mine = [i for i in call("GET", "issues?state=open&per_page=100") if i["title"] == TITLE]
    if res["ok"]:
        for i in mine: call("PATCH", "issues/%d" % i["number"], {"state": "closed"})
        return "closed" if mine else "nothing to tell"
    if not mine:
        call("POST", "issues", {"title": TITLE, "body": text(res), "assignees": [OWNER]}); return "opened"
    if (mine[0]["body"] or "").strip() == text(res).strip(): return "already told"
    call("PATCH", "issues/%d" % mine[0]["number"], {"body": text(res)}); call("POST", "issues/%d/comments" % mine[0]["number"], {"body": text(res)}); return "told the change"

if __name__ == "__main__":
    res = look()
    if not res["ok"] and not DRY: time.sleep(120); res = look()   # leaves out a short hiccup
    res = dict({"checked_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, **res)
    print(json.dumps(res, indent=1, ensure_ascii=False))
    if DRY: print("\n--- mail ---\n" + (text(res) if not res["ok"] else "none")); sys.exit()
    told = tell(res); print("Issue:", told)   # first the mail, then the file: a failed write must not swallow a fault
    save(res)
