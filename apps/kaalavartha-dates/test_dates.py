# No network: python test_dates.py
import datetime as dt
from dates import *

class Fake:
    def __init__(self, days): self.days, self.failed = days, {}
    def lib(self, cc, y): return sorted((D(d), n) for c, d, n in self.days if c == cc and d.startswith(str(y)))
    def google(self, cal): return sorted((D(d), n) for c, d, n in self.days if c == cal)
    def nager(self, cc, y): return []

def run(days, old={}, today="2026-12-26"):
    return build(Fake(days), old, D(today), "t")
def row(out, key):
    f, y = key.rsplit("-", 1)
    return next(((w[2], w[3]) for w in out["when"] if w[0] == f and w[1] == int(y)), None)

base = [("IN", "2027-01-15", "Pongal"), ("indian", "2027-01-15", "Pongal"), ("IN", "2027-03-10", "Eid al-Fitr"), ("indian", "2027-03-10", "Ramzan Id/Eid-ul-Fitar (tentative)"),
        ("IN", "2027-10-29", "Diwali"), ("indian", "2027-10-29", "Diwali/Deepavali"), ("IL", "2027-12-25", "Hanukkah"), ("US", "2027-07-04", "Independence Day")]
a = run(base)
assert row(a, "pongal-2027") == ("2027-01-13", "2027-01-19"), a["when"]
assert a["info"]["pongal-2027"]["status"] == "confirmed" and a["info"]["eid-2027"]["status"] == "expected"
assert row(a, "newyear-2027") == ("2026-12-31", "2027-01-06")
assert row(a, "christmas-2027") == ("2027-12-21", "2027-12-27")
assert row(a, "hanukkah-2027") == ("2027-12-28", "2027-12-30"), row(a, "hanukkah-2027")   # between Christmas and New Year
assert any(x["day"] == "2027-07-04" and x["countries"] == ["US"] for x in a["national"])
# no two overlap
w = a["when"]; assert all(w[i][3] < w[i + 1][2] for i in range(len(w) - 1)), w
# moon: the day moves by one, the event follows while it is far away
later = [("IN", "2027-03-11", "Eid al-Fitr") if d == ("IN", "2027-03-10", "Eid al-Fitr") else d for d in base]
later = [("indian", "2027-03-11", "Eid al-Fitr") if d[0] == "indian" and "Eid" in d[2] else d for d in later]
b = run(later, a, "2027-03-01"); assert row(b, "eid-2027") == ("2027-03-10", "2027-03-16"), row(b, "eid-2027")
# once it has begun nothing moves it
c = run(later, a, "2027-03-09"); assert row(c, "eid-2027") == row(a, "eid-2027")
# a source that stops answering keeps the last good date and says so
e = run([], a, "2027-02-01"); assert row(e, "diwali-2027") == row(a, "diwali-2027") and any("diwali-2027" in p for p in e["problems"])
# two sources far apart: keep the old one
f = run([d for d in base if d[0] != "indian"] + [("indian", "2027-11-08", "Diwali")], a); assert row(f, "diwali-2027") == row(a, "diwali-2027") and any("disagree" in p for p in f["problems"])
# a single source that jumps is not believed
g = run([("IN", "2027-11-12", "Diwali")], a); assert row(g, "diwali-2027") == row(a, "diwali-2027")
assert parse_ics("BEGIN:VEVENT\r\nDTSTART;VALUE=DATE:20270115\r\nSUMMARY:Pon\r\n gal\r\nEND:VEVENT") == [(D("2027-01-15"), "Pongal")]
assert near_a_moon(a, D("2027-03-01")) and not near_a_moon(a, D("2027-01-01"))
print("all passed")
