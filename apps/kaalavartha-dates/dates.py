# Festival and national-day dates for Kaalavartha. No model calls. See README.md here.
# Reads free sources, compares them, keeps the last good list when something looks wrong, and writes dates.json.
import datetime as dt, json, os, re, sys, urllib.request
from tables import FESTIVALS, NATIONAL, GOOGLE_NATIONAL

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
FREEZE_DAYS = 2      # an event this close to opening (or already open, or over) is never changed again
YEARS_AHEAD = 3
D = dt.date.fromisoformat
day = dt.timedelta(days=1)


# ---------- sources ----------
def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "festival-dates/1.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8")


def parse_ics(text):
    """[(date, title)] from an iCalendar file of whole-day entries."""
    text = re.sub(r"\r?\n[ \t]", "", text)
    out = []
    for block in text.split("BEGIN:VEVENT")[1:]:
        d = re.search(r"^DTSTART[^:\n]*:(\d{8})", block, re.M)
        s = re.search(r"^SUMMARY[^:\n]*:(.*)$", block, re.M)
        if d and s:
            out.append((dt.datetime.strptime(d.group(1), "%Y%m%d").date(), s.group(1).strip()))
    return sorted(out)


class Sources:
    """lib: the python 'holidays' package (MIT). google: Google's public holiday calendars. nager: date.nager.at (open source)."""
    def __init__(self):
        self.cache, self.failed = {}, {}

    def _get(self, key, load):
        if key not in self.cache:
            try:
                got = load()
                if not got:
                    raise ValueError("empty answer")
                self.cache[key] = got
            except Exception as e:
                self.cache[key] = []
                self.failed[key] = f"{type(e).__name__}: {e}"[:200]
        return self.cache[key]

    def lib(self, cc, year):
        def load():
            import holidays
            cats = holidays.country_holidays(cc).supported_categories
            h = holidays.country_holidays(cc, years=year, language="en_US", categories=tuple(cats))
            return sorted((d, part) for d, n in h.items() for part in n.split("; "))
        return self._get(f"lib {cc} {year}", load)

    def google(self, cal):
        url = f"https://calendar.google.com/calendar/ical/en.{cal}%23holiday%40group.v.calendar.google.com/public/basic.ics"
        return self._get(f"google {cal}", lambda: parse_ics(fetch(url)))

    def nager(self, cc, year):
        url = f"https://date.nager.at/api/v3/PublicHolidays/{year}/{cc}"
        return self._get(f"nager {cc} {year}", lambda: [(D(x["date"]), x["name"]) for x in json.loads(fetch(url))])


def first(entries, pattern, lo, hi):
    """First entry between lo and hi whose name fits. -> (date, name) or None"""
    for d, n in entries:
        if lo <= d <= hi and re.search(pattern, n, re.I):
            return d, n
    return None


# ---------- festivals ----------
def season(f, year):
    """The part of the year a festival can fall in. A date outside it is a mistake in a source."""
    lo, hi = f["season"]
    return D(f"{year}-{lo}"), D(f"{year}-{hi}")


def easter(y):
    """Easter Sunday of the western churches (the rule of 1582, as worked out by Meeus)."""
    a, b, c = y % 19, y // 100, y % 100
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    l = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * l) // 451
    return dt.date(y, (h + l - 7 * m + 114) // 31, (h + l - 7 * m + 114) % 31 + 1)


def nth(y, month, weekday, n):
    d = dt.date(y, month, 1)
    return d + ((weekday - d.weekday()) % 7 + 7 * (n - 1)) * day


def look_up(src, fid, f, year):
    """-> (main day, other days seen, status info) or None when no source has it."""
    lo, hi = season(f, year)
    seen = []   # [source, date, unsure]
    if "fixed" in f:
        d = D(f"{year}-{f['fixed']}")
        return d, [], {"status": "confirmed", "sources": {"calendar": str(d)}}
    if "easter" in f or "nth" in f:
        d = easter(year) + f["easter"] * day if "easter" in f else nth(year, *f["nth"])
        return d, [], {"status": "confirmed", "sources": {"calendar": str(d)}}
    for cc, pat in f.get("lib", []):
        hit = first(src.lib(cc, year), pat, lo, hi)
        if hit:
            seen.append([f"holidays {cc}", hit[0], "estimated" in hit[1].lower()])
    for cal, pat in f.get("google", []):
        hit = first(src.google(cal), pat, lo, hi)
        if hit:
            seen.append([f"google {cal}", hit[0], "tentative" in hit[1].lower()])
    if not seen:
        return None
    main = seen[0][1]
    others = sorted({d for _, d, _ in seen[1:] if d != main})
    info = {"sources": {s: str(d) for s, d, _ in seen}}
    agree = len(seen) > 1 and not others and not any(u for _, _, u in seen)
    info["status"] = "confirmed" if agree else "expected"
    return main, others, info


def window(f, main, others):
    near = [o for o in others if abs((o - main).days) <= 3]
    days = [main] + near
    before, after = f["window"]
    frm = min(days) - before * day
    to = max(min(days) + after * day, max(days) + day)
    return frm, to


def festivals(src, old, today, problems):
    """-> {event id: row}. row = {festival, year, from, to, day, status, sources}"""
    rows = dict(old)
    for year in range(today.year, today.year + YEARS_AHEAD + 1):
        for fid, f in FESTIVALS.items():
            key = f"{fid}-{year}"
            prev = old.get(key)
            if prev and D(prev["from"]) <= today + FREEZE_DAYS * day:
                continue                                   # begun or about to: never touched
            found = look_up(src, fid, f, year)
            if not found:
                if prev:
                    problems.append(f"{key}: no source has a date any more, keeping {prev['day']}")
                elif year <= today.year + 1:
                    problems.append(f"{key}: no source has a date")
                continue
            main, others, info = found
            far = [o for o in others if abs((o - main).days) > 3]
            if far:
                problems.append(f"{key}: sources disagree ({info['sources']})" + (f", keeping {prev['day']}" if prev else ", left out"))
                continue
            if prev and abs((main - D(prev["day"])).days) > (3 if f.get("moon") else 1) and len(info["sources"]) < 2:
                problems.append(f"{key}: the date jumped from {prev['day']} to {main} and only one source says so, keeping {prev['day']}")
                continue
            if f.get("moon") and (main - today).days > 3:
                info["status"] = "expected"                # the moon has not been seen yet
            frm, to = window(f, main, others)
            frm = f.get("from_fixed") and D(f["from_fixed"].replace("Y-1", str(year - 1))) or frm
            if frm <= today + FREEZE_DAYS * day and prev:
                continue                                   # a move that would open it at once or under somebody
            if frm <= today and not prev:
                continue                                   # over, or half over, before we ever listed it
            rows[key] = {"festival": fid, "year": year, "from": str(frm), "to": str(to), "day": str(main), **info}
    return rows


def fit(rows, today, old=()):
    """No two festivals overlap, but for those marked beside. Begun ones stay as they are. Then every
    festival first gets a few days around its own day, biggest first, and after that each grows into what is still free. -> (when rows, clashes)"""
    order = list(FESTIVALS)                                # biggest first
    begun = [k for k, r in rows.items() if D(r["from"]) <= today + FREEZE_DAYS * day]
    rest = sorted((k for k in rows if k not in begun), key=lambda k: (order.index(rows[k]["festival"]), rows[k]["from"]))
    taken, got, clashes, wanted = {}, {}, [], []           # taken: date -> event id. wanted: windows of bigger ones

    def free(d):
        return d not in taken

    def marked(k, what):
        return FESTIVALS[rows[k]["festival"]].get(what)

    def claim(k, a, b):
        got[k] = [a, b]
        for i in range((b - a).days + 1):
            taken[a + i * day] = k

    was = {f"{w[0]}-{w[1]}": (D(w[2]), D(w[3])) for w in old}
    for k in begun:                                        # with the days the list gave them, not all they once wished for
        a, b = was.get(k) or (D(rows[k]["from"]), D(rows[k]["to"]))
        if marked(k, "beside"):
            got[k] = [a, b]
        else:
            claim(k, a, b)
    for k in rest:
        if marked(k, "beside"):
            got[k] = [D(rows[k]["from"]), D(rows[k]["to"])]
    rest = [k for k in rest if k not in got]
    for group in ([k for k in rest if not marked(k, "small")], [k for k in rest if marked(k, "small")]):
        for k in group:                                       # the heart of each one
            r = rows[k]
            frm, to, main = D(r["from"]), D(r["to"]), D(r["day"])
            core = [main + i * day for i in range(FESTIVALS[r["festival"]].get("core", 1))]
            open_ = [d for d in core if frm <= d <= to and free(d)]
            # one with several days of its own starts where no bigger festival wants to be, if it can
            start = next((d for d in open_ if len(core) > 1 and not any(x <= d <= y for x, y in wanted)), open_[0] if open_ else None)
            wanted.append((frm, to))
            if start is None:
                clashes.append(f"{k}: left out, its days are taken by a bigger festival")
                continue
            a = b = start
            if a - day >= frm and free(a - day) and len(core) == 1:
                a -= day
            while (b - a).days < 2 and b + day <= to and free(b + day):
                b += day
            claim(k, a, b)
        for k in group:                                        # then the rest of its days
            if k not in got:
                continue
            frm, to = D(rows[k]["from"]), D(rows[k]["to"])
            a, b = got[k]
            most = FESTIVALS[rows[k]["festival"]].get("most", 99)
            while a - day >= frm and free(a - day) and (b - a).days + 1 < most:
                a -= day
                taken[a] = k
            while b + day <= to and free(b + day) and (b - a).days + 1 < most:
                b += day
                taken[b] = k
            got[k] = [a, b]
            if (a, b) != (frm, to) and (b - a).days + 1 < most:
                clashes.append(f"{k}: now {a} to {b} instead of {frm} to {to}")
    when = [[rows[k]["festival"], rows[k]["year"], str(a), str(b)] for k, (a, b) in got.items()]
    return sorted(when, key=lambda w: w[2]), sorted(clashes)


# ---------- national days ----------
def national(src, old, today, problems):
    """-> {"2027-08-15": {"countries": [...], "checked": {cc: n sources}}}. Every date must be backed by a source."""
    days = {d: list(v) for d, v in old.items() if D(d) <= today + FREEZE_DAYS * day}
    unbacked = []
    for year in range(today.year, today.year + 2):
        for cc, (mmdd, pat) in NATIONAL.items():
            lo, hi = D(f"{year}-01-01"), D(f"{year}-12-31")
            want = D(f"{year}-{mmdd}") if mmdd else None
            found, backers = want, 0
            for entries in (src.lib(cc, year), src.nager(cc, year), src.google(GOOGLE_NATIONAL[cc]) if cc in GOOGLE_NATIONAL else []):
                hit = first(entries, pat, want or lo, want or hi)
                if hit:
                    backers += 1
                    found = found or hit[0]
            if not backers:
                unbacked.append(f"{cc} {year}")
                continue
            if found > today + FREEZE_DAYS * day:
                days.setdefault(str(found), []).append(cc)
    if unbacked:
        problems.append("national days with no source, left out: " + ", ".join(unbacked))
    return {d: sorted(set(v)) for d, v in sorted(days.items())}


# ---------- the run ----------
def build(src, old, today, now):
    problems = []
    rows = festivals(src, old.get("rows", {}), today, problems)
    nat = national(src, {x["day"]: x["countries"] for x in old.get("national", [])}, today, problems)
    when, clashes = fit(rows, today, old.get("when", ()))
    info = {k: {x: r[x] for x in ("day", "status", "sources")} for k, r in sorted(rows.items())}
    out = {"v": 1, "made": now, "when": when, "info": info,
           "national": [{"day": d, "countries": c} for d, c in nat.items()],
           "clashes": clashes, "rows": rows,
           "problems": problems + [f"source failed: {k}: {v}" for k, v in sorted(src.failed.items()) if not k.startswith(("lib", "nager"))]}
    return out


def changes(old, new):
    a = {f"{w[0]}-{w[1]}": (w[2], w[3]) for w in old.get("when", [])}
    b = {f"{w[0]}-{w[1]}": (w[2], w[3]) for w in new.get("when", [])}
    return [f"{k}: {a.get(k)} -> {b.get(k)}" for k in sorted(set(a) | set(b)) if a.get(k) != b.get(k)]


def near_a_moon(old, today):
    return any(FESTIVALS.get(r["festival"], {}).get("moon") and -1 <= (D(r["day"]) - today).days <= 14
               for r in old.get("rows", {}).values())


def main():
    now = dt.datetime.now(IST)
    today = now.date()
    dry = os.environ.get("DRY_RUN") == "1"
    import boto3
    from botocore.exceptions import ClientError
    s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                      aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
    bucket = "kaalavartha-data"
    try:
        old = json.loads(s3.get_object(Bucket=bucket, Key="dates.json")["Body"].read())
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("NoSuchKey", "404"):
            raise                                          # never start again from nothing because R2 had a bad moment
        old = {}
    if os.environ.get("ONLY_NEAR_MOON") == "1" and not near_a_moon(old, today):
        print("No moon festival within two weeks; the daily run is enough.")
        return 0
    sources = Sources()
    fresh = os.environ.get("FRESH") == "1"              # only for before events are in players' hands
    new = build(sources, {} if fresh else old, today, now.isoformat(timespec="seconds"))
    for title, lines in (("Changed", changes(old, new)), ("Clashes", new["clashes"]), ("Problems", new["problems"])):
        print(f"\n{title}: {len(lines)}")
        print("\n".join("  " + x for x in lines))
    print("\nThe next year:")
    soon = str(today + 370 * day)
    for f, y, a, b in new["when"]:
        if str(today) <= b and a <= soon:
            i = new["info"][f"{f}-{y}"]
            print(f"  {f}-{y}: {a} to {b}, day {i['day']} {i['status']} ({', '.join(i['sources'])})")
    other = [k for k in sources.failed if k.startswith("nager")]
    print(f"\n{len(other)} countries or years date.nager.at does not cover")
    print(f"\n{len(new['when'])} festivals, {len(new['national'])} national days")
    if (not fresh and len(new["when"]) < len(old.get("when", [])) - 3) or not new["when"]:
        print("The new list is much shorter than the last good one. Not published.")
        return 1
    body = json.dumps(new, separators=(",", ":"), ensure_ascii=False).encode()
    if not dry:
        s3.put_object(Bucket=bucket, Key="dates.json", Body=body, ContentType="application/json")
        if changes(old, new) or old.get("national") != new["national"]:
            s3.put_object(Bucket=bucket, Key=f"history/{now:%Y-%m-%dT%H%M}.json", Body=body, ContentType="application/json")
    # a red run is how a failure gets seen (status/jobs.json); the good parts are already published
    return 1 if new["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
