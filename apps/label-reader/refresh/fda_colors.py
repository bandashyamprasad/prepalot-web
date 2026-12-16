"""Parse FDA 'Regulatory Status of Color Additives' CSV (downloaded via the FDA's own Excel/CSV download
button, saved as raw\\ColorAdditives.csv) into ingredients.csv, rules.csv, diff.csv, inventory.csv.
Run: python -I build_colors.py   (script lives outside raw\\)"""
import csv, os, sys, re, hashlib, datetime
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from common import ING_HEADER, RULE_HEADER, INV_HEADER, DIFF_HEADER, write_csv, clean, norm, cas_of, key_of

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw", "ColorAdditives.csv")
SRC_URL = "https://www.hfpappexternal.fda.gov/scripts/fdcc/index.cfm?set=ColorAdditives"
SRC_DATE = "downloaded " + (os.environ.get("LR_DATE") or __import__("datetime").date.today().isoformat())
SRC_FILE = "ColorAdditives.csv"
OLD_INGS = ""

csv.field_size_limit(10**9)

def status_of(s):
    s = clean(s).lower()
    if "delisted" in s:
        return "banned"
    if "provisional" in s:
        return "other"
    if "permanent" in s:
        return "permitted"
    return "other"

USE_MAP = {"foods": "food", "drugs": "drug", "cosmetics": "cosmetic"}

def main():
    with open(RAW, encoding="utf-8", errors="replace", newline="") as f:
        lines = f.read().splitlines()
    hdr_i = next(i for i, l in enumerate(lines) if l.startswith("CAS Reg No"))
    rows = list(csv.reader(lines[hdr_i:]))
    head = [h.strip() for h in rows[0]]
    ix = {h: i for i, h in enumerate(head)}
    ings, rules, skipped = {}, [], {"no_name": 0, "device_only": 0, "no_status": 0}
    for r in rows[1:]:
        if len(r) < len(head) - 5:
            continue
        g = lambda k: clean(r[ix[k]]) if k in ix and ix[k] < len(r) else ""
        name = g("Color")
        if not name:
            skipped["no_name"] += 1
            continue
        cas = cas_of(g("CAS Reg No or other ID code"))
        ec = g("EEC No")
        status = status_of(g("Status"))
        if not g("Status"):
            skipped["no_status"] += 1
        uses = [u.strip().lower() for u in re.split(r",| and ", g("Use")) if u.strip()]
        former = [u.strip().lower() for u in re.split(r",| and ", g("Former use")) if u.strip()]
        segs = sorted({USE_MAP[u.replace("formerly ", "")] for u in uses if u.replace("formerly ", "") in USE_MAP})
        if status == "banned" and not segs:
            segs = sorted({USE_MAP[u.replace("formerly ", "")] for u in former if u.replace("formerly ", "") in USE_MAP})
        key = key_of(name)
        if not segs:
            skipped["device_only"] += 1
        # ingredients: one row per colour key
        if key not in ings:
            ings[key] = {"key": key, "name": name, "cas": cas, "ec": ec, "e_number_or_ins": "",
                         "inn": "", "synonyms": g("Other names")[:500], "segments": ";".join(segs),
                         "function": "colour additive", "source_file": SRC_FILE,
                         "source_ref": g("END NOTES")[:100], "unii": "", "inchikey": "",
                         "parent_or_form": "", "source_url": SRC_URL, "source_date": SRC_DATE}
        else:
            e = ings[key]
            e["segments"] = ";".join(sorted(set(e["segments"].split(";")) | set(segs)) - {""})
        for seg in (segs or []):
            rules.append({"key": key, "region": "US", "country": "US", "segment": seg, "status": status,
                          "max_limit": "", "conditions": g("RESTRICTIONS")[:500],
                          "regulation": "21 CFR (colour additive listing)",
                          "annex_or_entry": g("Status")[:120], "source_url": SRC_URL,
                          "source_date": SRC_DATE, "source_file": SRC_FILE})
    ing_rows = list(ings.values())
    write_csv(os.path.join(HERE, "ingredients.csv"), ING_HEADER, ing_rows)
    write_csv(os.path.join(HERE, "rules.csv"), RULE_HEADER, rules)

    # diff vs previous refresh copy (eCFR-based), match on CAS then normalised name
    old = []
    if os.path.exists(OLD_INGS):
        with open(OLD_INGS, encoding="utf-8", errors="replace", newline="") as f:
            old = list(csv.DictReader(f))
    old_cas = {o["cas"]: o for o in old if o.get("cas")}
    old_name = {norm(o["name"]): o for o in old}
    seen_old, diff = set(), []
    for n in ing_rows:
        o, basis = None, ""
        if n["cas"] and n["cas"] in old_cas:
            o, basis = old_cas[n["cas"]], "cas"
        elif norm(n["name"]) in old_name:
            o, basis = old_name[norm(n["name"])], "name"
        if o is None:
            diff.append({"change": "new", "match_basis": "", "source": "fda", "name_new": n["name"],
                         "name_old": "", "cas_new": n["cas"], "cas_old": "", "unii_new": "", "unii_old": "",
                         "note": ""})
        else:
            seen_old.add(o["key"])
            if (o["name"], o["cas"]) != (n["name"], n["cas"]):
                diff.append({"change": "changed", "match_basis": basis, "source": "fda", "name_new": n["name"],
                             "name_old": o["name"], "cas_new": n["cas"], "cas_old": o["cas"],
                             "unii_new": "", "unii_old": "", "note": ""})
    for o in old:
        if o["key"] not in seen_old and o["key"] not in {n["key"] for n in ing_rows}:
            diff.append({"change": "removed", "match_basis": "", "source": "fda", "name_new": "",
                         "name_old": o["name"], "cas_new": "", "cas_old": o["cas"], "unii_new": "",
                         "unii_old": "", "note": "not in FDA status list download"})
    write_csv(os.path.join(HERE, "diff.csv"), DIFF_HEADER, diff)

    sha = hashlib.sha256(open(RAW, "rb").read()).hexdigest()[:16]
    inv = [["raw\\ColorAdditives.csv", str(os.path.getsize(RAW)), "", "FDA status list CSV (all colours, status, use, restrictions)",
            f"{len(rows)-1} data rows read; sha256 {sha}"],
           ["build_colors.py", str(os.path.getsize(__file__)), "", "parser", ""],
           ["diff.csv", "", "", "diff vs previous refresh copy", f"{len(diff)} rows"]]
    write_csv(os.path.join(HERE, "inventory.csv"), INV_HEADER, inv)
    from collections import Counter
    print("ingredients", len(ing_rows), "rules", len(rules), "diff", Counter(d["change"] for d in diff),
          "skipped", skipped, "status", Counter(r["status"] for r in rules))

if __name__ == "__main__":
    main()
