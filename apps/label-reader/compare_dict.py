"""Compare the live dictionary with the one just built: entries added, removed, and entries whose rules (grades) changed.
  python compare_dict.py LIVE.json.gz NEW.json.gz [details.txt]
Prints counts only (this repository is public); names of changed entries go to the details file when one is given.
Exit 1 when an entry that exists in both has different rules, or an old entry has gone, so a data-only addition can be checked."""
import gzip, json, sys


def load(p):
    d = json.load(gzip.open(p, "rt", encoding="utf-8"))
    out = {}
    for r in d["ingredients"]:
        rules = sorted(json.dumps([d["jurisdictions"][x[0]], d["status"][x[1]], x[2], x[3], d["sources"][x[4]]], ensure_ascii=False) for x in r[5])
        g = sorted(json.dumps([d["jurisdictions"][x[0]], d["status"][x[1]], x[2], x[3]], ensure_ascii=False) for x in r[5])
        out[("cid", r[6]) if r[6] else ("name", r[1].lower())] = (r[1], g, r[2], rules)
    return out


live, new = load(sys.argv[1]), load(sys.argv[2])
added = [k for k in new if k not in live]
newnames = {v[0].lower() for v in new.values()}
removed = [k for k in live if k not in new and live[k][0].lower() not in newnames]  # a renamed key or a changed PubChem id is not a removal
changed = [k for k in live if k in new and live[k][1] != new[k][1]]
flags = [k for k in live if k in new and live[k][2] != new[k][2]]
print("live %d, new %d, added %d, removed %d, grades changed %d, flags changed %d" % (len(live), len(new), len(added), len(removed), len(changed), len(flags)))
if len(sys.argv) > 3:
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        for lab, ks, src in (("added", added, new), ("removed", removed, live), ("grades changed", changed, live), ("flags changed", flags, live)):
            f.write("## %s (%d)\n" % (lab, len(ks)))
            for k in ks[:2000]:
                f.write("%s\n" % src[k][0])
                if lab == "grades changed":
                    a_, b_ = set(live[k][1]), set(new[k][1])
                    for x in sorted(a_ - b_)[:3]:
                        f.write("   was only live: %s\n" % x[:200])
                    for x in sorted(b_ - a_)[:3]:
                        f.write("   only in new: %s\n" % x[:200])
relabelled = [k for k in live if k in new and live[k][1] == new[k][1] and live[k][3] != new[k][3]]
print("source wording changed only (grade the same): %d" % len(relabelled))
sys.exit(1 if (changed or removed) else 0)
