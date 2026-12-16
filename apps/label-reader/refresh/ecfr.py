"""Parse eCFR title 21 full XML (raw\\part{N}.xml, versioner 2026-12-14) for parts 70-82 and 170-189.
One rule row per section; ingredients from substance-list parts. Run: python -I build_ecfr.py"""
import os, re, sys, glob, collections
import xml.etree.ElementTree as ET
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
VERSION = os.environ["LR_ECFR_DATE"]
SRC_DATE = f"{VERSION} (eCFR up-to-date as of {VERSION})"
PARTS = [70, 71, 72, 73, 74, 81, 82] + list(range(170, 190))
SUBSTANCE_PARTS = {73, 74, 82, 172, 173, 174, 175, 176, 177, 178, 180, 181, 182, 183, 184, 185, 186, 189}
STATUS_BY_PART = {189: "banned", 180: "other", 170: "other", 171: "other", 179: "other", 70: "other", 71: "other",
                  72: "other", 81: "other", 82: "other"}
MAX_RE = re.compile(r"\b(not to exceed|not more than|shall not exceed|may not exceed|maximum|up to a level)\b", re.I)
USE_RE = re.compile(r"\b(may be safely used|may be used|is used|used as|used in|may be added)\b", re.I)

def pick(body, rx):
    for sent in re.split(r"(?<=[.;])\s+", body):
        if rx.search(sent):
            return C.clean(sent)[:200]
    return ""

def text_of(el):
    return C.clean(" ".join(el.itertext()))

def walk(el, subpart_title, out):
    for ch in el:
        t = ch.get("TYPE", "")
        if t == "SUBPART":
            head = ch.find("HEAD")
            walk(ch, text_of(head) if head is not None else subpart_title, out)
        elif t == "SECTION":
            out.append((ch, subpart_title))
        else:
            walk(ch, subpart_title, out)

def seg_from_subpart(title):
    t = (title or "").lower()
    segs = [s for s, w in [("food", "food"), ("drug", "drug"), ("cosmetic", "cosmetic")] if w in t]
    return "|".join(segs)

sections = []  # dicts
inv = []
for p in PARTS:
    f = os.path.join(RAW, f"part{p}.xml")
    if not os.path.exists(f):
        inv.append([f, 0, "", f"eCFR part {p}", "missing: download failed or part not in title 21"])
        continue
    size = os.path.getsize(f)
    try:
        root = ET.parse(f).getroot()
    except ET.ParseError as e:
        inv.append([f, size, "", f"eCFR part {p}", f"XML parse error: {e}"])
        continue
    found = []
    walk(root, "", found)
    n_used = 0
    for el, subj in found:
        num = el.get("N", "")
        m = re.search(r"(\d+\.\d+)", num)
        if not m:
            continue
        sec = m.group(1)
        head = el.find("HEAD")
        head_txt = text_of(head) if head is not None else ""
        name = re.sub(r"^§\s*\d+\.\d+\s*", "", head_txt).rstrip(". ").strip()
        body = text_of(el)
        reserved = bool(re.search(r"\[(Reserved|Removed)\]", head_txt + " " + body[:200], re.I))
        if not name or reserved:
            continue
        maxm = pick(body, MAX_RE)
        usem = pick(body, USE_RE)
        segs = seg_from_subpart(subj) if p in (73, 74, 81, 82) else "food"
        if p in (70, 71, 72, 81) and not segs:
            segs = ""
        status = STATUS_BY_PART.get(p, "permitted")
        sections.append({
            "part": p, "sec": sec, "name": name, "segs": segs, "status": status,
            "max": maxm,
            "use": usem,
            "subject": C.clean(subj)[:200], "src": f"part{p}.xml",
        })
        n_used += 1
    inv.append([f, size, "", f"eCFR title 21 part {p} (XML, versioner {VERSION})", f"used: {n_used} sections"])

print("sections", len(sections))
rules = []
for s in sections:
    url = f"https://www.ecfr.gov/current/title-21/part-{s['part']}/section-{s['sec']}"
    key = C.key_of(s["name"])
    rules.append({
        "key": key, "region": "US", "country": "United States", "segment": s["segs"] or "food" if s["part"] >= 170 else s["segs"],
        "status": s["status"], "max_limit": s["max"],
        "conditions": ("Prohibited in food: " if s["part"] == 189 else "") + s["use"],
        "regulation": f"21 CFR {s['sec']}", "annex_or_entry": s["sec"], "source_url": url,
        "source_date": SRC_DATE, "source_file": s["src"],
    })
C.write_csv(os.path.join(HERE, "rules.csv"), C.RULE_HEADER, rules)

# ingredients: one per distinct substance name across substance parts
ing = collections.OrderedDict()
for s in sections:
    if s["part"] not in SUBSTANCE_PARTS:
        continue
    key = C.key_of(s["name"])
    e = ing.get(key)
    ref = f"21 CFR {s['sec']}"
    url = f"https://www.ecfr.gov/current/title-21/part-{s['part']}/section-{s['sec']}"
    if e is None:
        ing[key] = {"key": key, "name": s["name"], "cas": "", "ec": "", "e_number_or_ins": "", "inn": "", "synonyms": "",
                    "segments": s["segs"] or "food", "function": s["subject"], "source_file": s["src"], "source_ref": ref,
                    "unii": "", "inchikey": "", "parent_or_form": "", "source_url": url, "source_date": SRC_DATE}
    else:
        if ref not in e["source_ref"]:
            e["source_ref"] += "; " + ref
        for seg in (s["segs"] or "food").split("|"):
            if seg and seg not in e["segments"].split("|"):
                e["segments"] = "|".join(x for x in e["segments"].split("|") + [seg] if x)
C.write_csv(os.path.join(HERE, "ingredients.csv"), C.ING_HEADER, list(ing.values()))

# section-level diff against old US rules citing the same parts
old = []
import csv
with open(os.path.join(C.BASE, "us", "rules.csv"), encoding="utf-8", errors="replace", newline="") as fh:
    for r in csv.DictReader(fh):
        m = re.match(r"21 CFR (\d+)\.(\d+)", r.get("regulation", ""))
        if m and int(m.group(1)) in PARTS:
            old.append(r)
old_secs = {}
for r in old:
    sec = re.match(r"21 CFR (\d+\.\d+)", r["regulation"]).group(1)
    old_secs.setdefault(sec, r)
new_secs = {}
for s in sections:
    new_secs.setdefault(s["sec"], s)
diff = []
for sec, s in sorted(new_secs.items()):
    if sec not in old_secs:
        diff.append({"change": "new", "match_basis": "section", "source": "ecfr_70_82_170_189", "name_new": s["name"],
                     "note": f"21 CFR {sec} not in old US rules"})
    elif (old_secs[sec].get("status") or "") != s["status"]:
        diff.append({"change": "changed", "match_basis": "section", "source": "ecfr_70_82_170_189",
                     "name_new": s["name"], "name_old": old_secs[sec].get("key", ""),
                     "note": f"21 CFR {sec}: status differs (old {old_secs[sec].get('status')}, new {s['status']})"})
for sec, r in sorted(old_secs.items()):
    if sec not in new_secs:
        diff.append({"change": "removed", "match_basis": "section", "source": "ecfr_70_82_170_189",
                     "name_old": r.get("key", ""), "note": f"21 CFR {sec} in old US rules, not in eCFR 2026-12-14 parts"})
C.write_diff(os.path.join(HERE, "diff.csv"), diff)

C.write_csv(os.path.join(HERE, "inventory.csv"), C.INV_HEADER, inv)
cnt = collections.Counter(d["change"] for d in diff)
by_part = collections.Counter(s["part"] for s in sections)
status_c = collections.Counter(r["status"] for r in rules)
with open(os.path.join(HERE, "report.md"), "w", encoding="utf-8") as f:
    f.write(f"""# eCFR 21 CFR parts 70-82 and 170-189 (refresh)

- Version: eCFR versioner, title 21, issue date {VERSION} (up to date as of {VERSION}).
- Source: https://www.ecfr.gov/api/versioner/v1/full/{VERSION}/title-21.xml?part=N (needs compressed response). Public-domain US regulation text.
- Parts downloaded: {', '.join(str(p) for p in PARTS if os.path.exists(os.path.join(RAW, f'part{p}.xml')))}
- Parts 72, 183, 185, 187, 188 returned 404 (not in title 21 at this date); see inventory.csv for others.
- Sections parsed (non-reserved): {len(sections)} by part {dict(sorted(by_part.items()))}
- Rules rows: {len(rules)} by status {dict(status_c)}
- Ingredients (substance parts): {len(ing)}
- Max levels: taken from the first sentence in each section with 'not to exceed' / 'not more than' / 'maximum' wording. Check max_limit before use; it is a text snippet, not a parsed number.
- Diff vs old US rules (sections 21 CFR 70-82 and 170-189 cited there), section level, status only: new {cnt.get('new', 0)}, changed {cnt.get('changed', 0)}, removed {cnt.get('removed', 0)}. Old rules carried no max levels, so max-level differences are not counted. Details in diff.csv.
- Ingredients have no CAS, UNII or E-number (the eCFR text does not carry them).
""")
print("parts", dict(by_part), "rules", len(rules), "ingredients", len(ing), dict(cnt), dict(status_c))
