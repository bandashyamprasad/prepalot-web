#!/usr/bin/env python3
"""Build pet toxin refresh CSVs (segment petfood, one row per toxin). Run: python -I build_petfood.py (in petfood folder).
Source: raw/cornell_small_animal_toxins.html = Cornell University College of Veterinary Medicine,
'Small Animal Toxins' clinical care guideline (page undated; retrieved 2026-12-16).
Sections used: Foods; Household Products; Other Medicinal Products (xylitol). Veterinary guidance, not a regulation,
so status is 'other' and the wording of the source is kept in conditions.
"""
import csv, html, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "raw", "cornell_small_animal_toxins.html")
URL = "https://www.vet.cornell.edu/hospitals/pharmacy/consumer-clinical-care-guidelines-animals/small-animal-toxins"
DATE = __import__("os").environ.get("LR_DATE") or __import__("datetime").date.today().isoformat()
ING_HDR = ["key","name","cas","ec","e_number_or_ins","inn","synonyms","segments","function","source_file","source_ref","unii","inchikey","parent_or_form","source_url","source_date"]
RUL_HDR = ["key","region","country","segment","status","max_limit","conditions","regulation","annex_or_entry","source_url","source_date","source_file"]
s = open(SRC, encoding="utf-8", errors="replace").read()
body = re.search(r"<main.*?</main>", s, re.S)
t = body.group(0) if body else s
t = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", t, flags=re.S)
t = html.unescape(re.sub(r"<br\s*/?>|</p>|</li>|</h\d>|</div>", "\n", t))
t = re.sub(r"<[^>]+>", " ", t)
L = [re.sub(r"\s+", " ", x).strip() for x in t.split("\n")]
L = [x for x in L if x]
def section(name, stop_names):
    i = L.index(name)
    out = []
    for x in L[i + 1:]:
        if x in stop_names:
            break
        out.append(x)
    return out
SECTIONS = ["Foods", "Household Products", "Other Medicinal Products", "Over The Counter Medications", "Plants"]
rows = []
EFFECT = re.compile(r"^(Toxic|Can |May |Not |Roxic|Highly|Absorbed|Do NOT|Causes|Could|Hypo|Ingestion|Contains|Very|Possibly|Mildly|Severe|Can cause)", re.I)
SUBLINE = re.compile(r"^(Examples|examples|further identification|use:|Use:|Found|found in)", re.I)
for sec in ["Foods", "Household Products", "Other Medicinal Products"]:
    items = section(sec, [x for x in SECTIONS if x != sec] + ["Medications", "Pesticides", "Plants"])
    items = [x for x in items if x]
    cur = None
    for idx, x in enumerate(items):
        nxt = items[idx + 1] if idx + 1 < len(items) else ""
        is_effect = bool(EFFECT.match(x)) or bool(SUBLINE.match(x))
        if not is_effect and (EFFECT.match(nxt) or SUBLINE.match(nxt)) and not SUBLINE.match(x):
            cur = {"name": x, "examples": "", "effect": "", "sec": sec}
            rows.append((sec, cur))
        elif cur is None:
            continue
        elif x.startswith("Examples") or x.startswith("examples"):
            cur["examples"] = re.sub(r"^[Ee]xamples:?\s*", "", x)
        elif SUBLINE.match(x):
            cur["effect"] = (cur["effect"] + "; " + x).strip("; ")
        else:
            cur["effect"] = (cur["effect"] + "; " + x).strip("; ")
ing, rul, seen = [], [], set()
for sec, r in rows:
    k = r["name"].lower()
    if k in seen or not r["name"]:
        continue
    seen.add(k)
    ing.append({"key": k, "name": r["name"], "cas": "", "ec": "", "e_number_or_ins": "", "inn": "",
                "synonyms": r["examples"], "segments": "petfood", "function": "pet toxin (" + sec + ")",
                "source_file": "petfood/raw/cornell_small_animal_toxins.html", "source_ref": sec,
                "unii": "", "inchikey": "", "parent_or_form": "", "source_url": URL, "source_date": DATE})
    rul.append({"key": k, "region": "US (veterinary guidance)", "country": "US", "segment": "petfood", "status": "other",
                "max_limit": "", "conditions": r["effect"] or "Toxic (see source)",
                "regulation": "Veterinary guidance: Cornell University College of Veterinary Medicine (not a regulation)",
                "annex_or_entry": sec, "source_url": URL, "source_date": DATE,
                "source_file": "petfood/raw/cornell_small_animal_toxins.html"})
def w(p, h, rs):
    with open(p, "w", newline="", encoding="utf-8") as f:
        x = csv.DictWriter(f, fieldnames=h, extrasaction="ignore"); x.writeheader(); x.writerows(rs)
w(os.path.join(HERE, "ingredients.csv"), ING_HDR, ing)
w(os.path.join(HERE, "rules.csv"), RUL_HDR, rul)
print("toxin rows", len(ing))
