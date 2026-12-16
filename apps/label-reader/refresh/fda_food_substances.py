"""Parse FDA 'Substances Added to Food' export (raw\\food_substances.xls, really CSV, cp1252).
Writes ingredients.csv, rules.csv, inventory.csv, diff.csv, report.md in this folder.
Run: python -I build_food.py  (from this folder)."""
import csv, io, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw", "food_substances.xls")
SRC_URL = "https://hfpappexternal.fda.gov/scripts/fdcc/?set=FoodSubstances"
SRC_DATE = "downloaded " + (os.environ.get("LR_DATE") or __import__("datetime").date.today().isoformat())
SRC_FILE = "food_substances.xls"

rows = list(csv.reader(io.open(RAW, encoding="cp1252", errors="replace", newline="")))
hdr_i = next(i for i, r in enumerate(rows) if r and r[0].startswith("CAS Reg No"))
h = rows[hdr_i]
data = [(hdr_i + 1 + i + 1, r) for i, r in enumerate(rows[hdr_i + 1:]) if r and any(c.strip() for c in r)]
col = {name: i for i, name in enumerate(h)}
T_RE = re.compile(r'=T\("([^"]+)"\)')

def split_names(s):
    parts = re.split(r"<br\s*/?>", s or "")
    out = []
    for p in parts:
        p = re.sub(r"^\s*(&diams;)?\s*", "", p.strip())
        if p:
            out.append(C.clean(p))
    return out

ingredients, rules = [], []
seen_keys = collections.Counter()
reg_cols = [i for i, n in enumerate(h) if n.startswith("Reg") or n.startswith("regs")]
status_counts = collections.Counter()
for rownum, r in data:
    r = r + [""] * (len(h) - len(r))
    name = C.clean(r[col["Substance"]])
    if not name:
        continue
    cas = C.cas_of(r[col["CAS Reg No (or other ID)"]])
    other = split_names(r[col["Other Names"]])
    function = "; ".join(x.strip(" ,") for x in split_names(r[col["Used for (Technical Effect)"]]) if x.strip(" ,"))
    key = C.key_of(name)
    seen_keys[key] += 1
    if seen_keys[key] > 1:
        key = f"{key} [row {rownum}]"
    ingredients.append({
        "key": key, "name": name, "cas": cas, "ec": "", "e_number_or_ins": "", "inn": "",
        "synonyms": "|".join(other), "segments": "food", "function": function,
        "source_file": SRC_FILE, "source_ref": f"row {rownum}", "unii": "", "inchikey": "",
        "parent_or_form": "", "source_url": SRC_URL, "source_date": SRC_DATE,
    })
    for i in reg_cols:
        for sec in T_RE.findall(r[i]):
            part = sec.split(".")[0]
            if part == "189":
                status = "banned"
            elif part.isdigit() and 170 <= int(part) <= 189:
                status = "permitted"
            else:
                status = "other"
            status_counts[status] += 1
            rules.append({
                "key": key, "region": "US", "country": "United States", "segment": "food",
                "status": status, "max_limit": "", "conditions": ("Used for: " + function) if function else "",
                "regulation": f"21 CFR {sec}", "annex_or_entry": sec, "source_url": SRC_URL,
                "source_date": SRC_DATE, "source_file": SRC_FILE,
            })
    # Reg columns holding plain text (no section ref) kept as 'other' so nothing is lost
    for i in reg_cols:
        txt = C.clean(r[i])
        if txt and not T_RE.search(txt) and i != col.get("FEMA No"):
            rules.append({
                "key": key, "region": "US", "country": "United States", "segment": "food",
                "status": "other", "max_limit": "", "conditions": C.clean(txt)[:300],
                "regulation": f"{h[i]} (FDA export)", "annex_or_entry": "", "source_url": SRC_URL,
                "source_date": SRC_DATE, "source_file": SRC_FILE,
            })

C.write_csv(os.path.join(HERE, "ingredients.csv"), C.ING_HEADER, ingredients)
C.write_csv(os.path.join(HERE, "rules.csv"), C.RULE_HEADER, rules)

# compare with old staging copy: rows in us/ingredients.csv sourced from FDA food substance list
old = C.load_old_ingredients(lambda r: "eafus" in (r.get("source_file") or ""))
diff, stats = C.diff_rows(ingredients, old, "fda_food_substances")
C.write_diff(os.path.join(HERE, "diff.csv"), diff)

inv = []
p = RAW
inv.append([p, os.path.getsize(p), "", "FDA Substances Added to Food CSV export (preamble, then CSV, cp1252)",
            f"used: {len(ingredients)} substances, {len(rules)} rule rows"])
C.write_csv(os.path.join(HERE, "inventory.csv"), C.INV_HEADER, inv)

with open(os.path.join(HERE, "report.md"), "w", encoding="utf-8") as f:
    f.write(f"""# FDA Substances Added to Food (refresh)

- Version: FDA page 'Last Updated 09/08/2026'; downloaded 2026-12-15.
- URL: {SRC_URL} (XML service downloadxls&set=FoodSubstances; file is CSV text with a preamble)
- Raw file sha256[:16]: {C.sha(RAW)}, size {os.path.getsize(RAW)} bytes

## Counts
- Substances (ingredients.csv): {len(ingredients)}
- Rule rows (rules.csv): {len(rules)} by status {dict(status_counts)}; plus plain-text 'other' rows for non-section entries.
- Max levels: not in this export (the export lists section references only).
- E/INS, UNII, InChIKey: not in this export (left blank).

## Diff vs old staging copy (us/ingredients.csv, source_file contains 'eafus')
- Old rows: {len(old)}; new: {stats['new']}; changed: {stats['changed']}; removed: {stats['removed']}; matched unchanged: {stats['matched_unchanged']}
- Details in diff.csv. Match order: CAS, E/INS, normalised name.

## Gaps
- Keys are lowercased names; duplicate names get ' [row N]' suffix.
- Section references are per-substance; part 189 rows are status banned (prohibited in food).
- Full 21 CFR text is not parsed here (see eCFR part of the refresh).
""")
print("ingredients", len(ingredients), "rules", len(rules), dict(status_counts), "diff", stats, "old", len(old))
