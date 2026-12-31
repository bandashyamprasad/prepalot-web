# The daily look at everything: are the sites up, did the timed jobs run and pass, what warnings are open?
# Uses only what is public (status/*.json, open issues, the sites themselves), so it needs no key and can run anywhere:
#   git pull && python3 apps/round/check.py
# Prints one line when all is well (exit 0), otherwise one line per fault (exit 1). It changes nothing.
import datetime as dt, glob, json, os, re, subprocess, sys, urllib.error, urllib.request
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
now = dt.datetime.now(dt.timezone.utc)
bad, note = [], []
SITES = ["https://pinakl.in", "https://pinakl.in/delete-account"] + ["https://%s.pinakl.in" % a for a in
         ("cruixo", "morcket", "ingresense", "swarashuddhi", "kaalavartha", "kaalavartha-live")] + ["https://routes.pinakl.in/health"]
# prepalot.in is left out: its own check (site-health.yml) looks at 240 pages and writes status/health.json, read below.
# Faults somebody already looks after: job file or warning title -> [last day to stay quiet, reason]. After that day it counts as a fault again.
KNOWN = {k: "%s, quiet until %s" % (why, day) for k, (day, why) in json.load(open(os.path.join(ROOT, "apps/round/known.json"))).items() if now.strftime("%Y-%m-%d") <= day}

def code(url):
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "apps-daily-round"}), timeout=30) as r: return r.status
        except urllib.error.HTTPError as e: c = e.code
        except Exception as e: c = type(e).__name__
    return c
for u in SITES:
    c = code(u)
    if c != 200: bad.append("Site %s answers %s" % (u, c))

def nums(field, top):
    if field.startswith("*"):
        step = int(field[2:]) if "/" in field else 1
        return set(range(0, top + 1, step))
    out = set()
    for p in field.split(","):
        a, _, b = p.partition("-"); out.update(range(int(a), int(b or a) + 1))
    return out
def slots(cron):  # start times of the last 45 days, newest first
    mi, hh, dom, mon, dow = cron.split()
    M, H, D, W = nums(mi, 59), nums(hh, 23), nums(dom, 31), nums(dow, 6)
    for back in range(45):
        d = now - dt.timedelta(days=back)
        if d.day in D and d.isoweekday() % 7 in W:
            for h in sorted(H, reverse=True):
                for m in sorted(M, reverse=True):
                    t = d.replace(hour=h, minute=m, second=0, microsecond=0)
                    if t <= now: yield t
jobs = json.load(open(os.path.join(ROOT, "status/jobs.json")))
done, age = jobs["jobs"], now - dt.datetime.fromisoformat(jobs["written_at"].replace("Z", "+00:00"))
if age > dt.timedelta(hours=6): bad.append("The list of finished jobs is %d hours old, so the timers or the log export have stopped" % (age.total_seconds() // 3600))
timed = 0
for path in sorted(glob.glob(os.path.join(ROOT, ".github/workflows/*.yml"))):
    f = os.path.basename(path)
    crons = re.findall(r"cron:\s*[\"']([^\"']+)[\"']", open(path, encoding="utf-8").read())
    j = done.get(f, {})
    if not crons or (f == "apps-round.yml" and os.environ.get("GITHUB_ACTIONS")): continue   # the daily look doesn't judge itself; run by hand it is judged too
    if f.startswith("apps-"): crons = crons[:1]   # the first line is the job's own time, as in apps-timer.yml; later lines are extra looks (Kaalavartha's dates near an Eid)
    timed += 1
    res = j.get("conclusion") or j.get("last_result") or j.get("result") or "?"
    last = j.get("last_run")
    due = [t for c in crons for t in slots(c) if now - t > dt.timedelta(hours=12)]   # 12 hours of grace, GitHub is often late
    if f in KNOWN: note.append("%s (%s)" % (f, KNOWN[f])); continue
    if not last: bad.append("%s has a timer but no run on record" % f)
    elif j.get("expect_hours"):   # Prepalot's daily jobs are started by its own timer, not at the cron time; the status file says how old a good run may be
        ok = j.get("last_success")
        if not ok or now - dt.datetime.fromisoformat(ok.replace("Z", "+00:00")) > dt.timedelta(hours=max(j["expect_hours"], 12)): bad.append("%s: last good run on record %s, expected every %d hours" % (f, (ok or "never")[:16], j["expect_hours"]))
    elif due and dt.datetime.fromisoformat(last.replace("Z", "+00:00")) < max(due): bad.append("%s was due %s, last run on record %s (a good run is sometimes not recorded: look before calling it missed)" % (f, max(due).strftime("%d %b %H:%M"), last[:16]))
    if last and res != "ok": bad.append("%s: last run %s" % (f, res))

h = json.load(open(os.path.join(ROOT, "status/health.json")))
if now - dt.datetime.fromisoformat(h["checked_at"].replace("Z", "+00:00")) > dt.timedelta(hours=36): bad.append("prepalot.in was last checked " + h["checked_at"][:16])
if h["pages_ok"] != h["pages_checked"]: bad.append("prepalot.in: %d of %d pages up" % (h["pages_ok"], h["pages_checked"]))
if not h["database"]["ok"]: bad.append("prepalot.in: database not answering")
def warnings():
    path, unread = "repos/bandashyamprasad/prepalot-web/issues?state=open&per_page=100", None
    try:   # the repository is public, so this needs no key
        with urllib.request.urlopen(urllib.request.Request("https://api.github.com/" + path, headers={"User-Agent": "apps-daily-round"}), timeout=30) as r: return json.load(r)
    except Exception: pass
    try: got = json.loads(subprocess.run(["gh", "api", path], capture_output=True, text=True).stdout)
    except Exception: return unread
    return got if isinstance(got, list) else unread
found = warnings()
for i in found or []:
    t = i["title"]
    if t == "Daily look: something needs attention": continue   # our own, from report.py
    if t in KNOWN: note.append("%s (%s)" % (t, KNOWN[t]))
    else: bad.append("Open warning: " + t)
well = "%d sites, prepalot.in %d pages, %d timed jobs." % (len(SITES), h["pages_ok"], timed)
print("\n".join(bad) if bad else ("All well: " if found is not None else "No fault in what was checked: ") + well)
if found is None: print("Not checked: the open warnings on GitHub (limits, keys that run out)")
if note: print("Known: " + "; ".join(note))
sys.exit(bool(bad))
