"""Compare the live dictionary with the one just built, so a publish is held when entries disappear or grades go missing.
  python compare_dict.py LIVE.json.gz NEW.json.gz DETAILS.txt [MAX_REMOVED MAX_LOST]
Matching is by PubChem id, then by name or synonym, then by a CAS held by fewer than 5 entries (row ids change at every build).
  removed = an old entry with no counterpart at all.  lost = an old (region, status) that no counterpart carries any more.
Prints counts only (this repository is public); names go to the details file. Exit 1 when removed or lost is above the limits (default 0 and 0)."""
import gzip, json, re, sys


def nrm(s):
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def load(p):
    d = json.load(gzip.open(p, "rt", encoding="utf-8"))
    out = []
    for r in d["ingredients"]:
        rules = {(d["jurisdictions"][x[0]], d["status"][x[1]]) for x in r[5]}
        out.append(dict(name=r[1], names=[r[1]] + list(r[4]), cas=[c for c in r[3] if c.startswith("cas:")], cid=r[6], flags=r[2], rules=rules,
                        src={(d["jurisdictions"][x[0]], d["status"][x[1]]): d["sources"][x[4]] for x in r[5]}))
    return out


live, new = load(sys.argv[1]), load(sys.argv[2])
max_removed = int(sys.argv[4]) if len(sys.argv) > 4 else 0
max_lost = int(sys.argv[5]) if len(sys.argv) > 5 else 0
by_cid, by_name, by_cas = {}, {}, {}
for i, e in enumerate(new):
    if e["cid"]:
        by_cid.setdefault(e["cid"], []).append(i)
    for n in e["names"]:
        by_name.setdefault(nrm(n), []).append(i)
    for c in e["cas"]:
        by_cas.setdefault(c, []).append(i)
removed, lost, added = [], [], 0
for e in live:
    cs = set(by_cid.get(e["cid"], [])) if e["cid"] else set()
    cs |= set(by_name.get(nrm(e["name"]), []))
    for c in e["cas"]:
        if len(by_cas.get(c, [])) < 5:
            cs |= set(by_cas.get(c, []))
    if not cs:
        removed.append(e["name"])
        continue
    have = set().union(*(new[i]["rules"] for i in cs))
    gone = e["rules"] - have
    if gone:
        lost.append((e["name"], sorted(gone), [e["src"][g][:80] for g in sorted(gone)]))
names_live = {nrm(n) for e in live for n in e["names"]}
added = sum(1 for e in new if nrm(e["name"]) not in names_live)
print("live %d, new %d, new names %d, removed %d, grades lost %d" % (len(live), len(new), added, len(removed), len(lost)))
if len(sys.argv) > 3:
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        f.write("## removed (%d)\n" % len(removed))
        f.writelines("%s\n" % n for n in removed)
        f.write("## grades lost (%d)\n" % len(lost))
        f.writelines("%s | %s | was from: %s\n" % (n, g, s) for n, g, s in lost)
sys.exit(1 if (len(removed) > max_removed or len(lost) > max_lost) else 0)
