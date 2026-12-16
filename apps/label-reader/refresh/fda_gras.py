"""Parse FDA GRAS Notices inventory export (raw\\grn_inventory.xls, CSV text with preamble, cp1252).
Writes ingredients.csv, rules.csv, inventory.csv, diff.csv, report.md here. Run: python -I build_gras.py"""
import csv, io, os, re, sys, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw", "grn_inventory.xls")
SRC_URL = "https://hfpappexternal.fda.gov/scripts/fdcc/?set=GRASNotices"
SRC_DATE = "downloaded " + (os.environ.get("LR_DATE") or __import__("datetime").date.today().isoformat())
SRC_FILE = "grn_inventory.xls"

rows = list(csv.reader(io.open(RAW, encoding="cp1252", errors="replace", newline="")))
hi = next(i for i, r in enumerate(rows) if r and r[0].startswith("GRAS Notice"))
h = rows[hi]
col = {n.strip(): i for i, n in enumerate(h)}
def g(r, name):
    i = col.get(name)
    return C.clean(r[i]) if i is not None and i < len(r) else ""

ingredients, rules = [], []
keys = collections.Counter()
status_counts = collections.Counter()
for n, r in enumerate(rows[hi + 1:], start=hi + 2):
    if not any(c.strip() for c in r):
        continue
    grn = re.sub(r'=T\("(\d+)"\)', r"\1", g(r, "GRAS Notice (GRN) No.")).strip('"')
    sub = g(r, "Substance")
    if not sub:
        continue
    use = g(r, "Intended Use")
    basis = g(r, "Basis")
    closure = g(r, "Date of closure")
    letter = g(r, "FDA's Letter")
    key = C.key_of(sub)
    keys[key] += 1
    if keys[key] > 1:
        key = f"{key} [GRN {grn}]"
    ingredients.append({
        "key": key, "name": sub, "cas": "", "ec": "", "e_number_or_ins": "", "inn": "", "synonyms": "",
        "segments": "food", "function": "", "source_file": SRC_FILE, "source_ref": f"GRN {grn}",
        "unii": "", "inchikey": "", "parent_or_form": "", "source_url": SRC_URL, "source_date": SRC_DATE,
    })
    cond = f"Intended use: {use}" + (f"; Basis: {basis}" if basis else "") + (f"; FDA letter: {letter}" if letter else "") + (f"; Notifier: {g(r,'Notifier')}" if g(r, 'Notifier') else "")
    status = "other"  # a GRAS notice is not an approval (see us/report.md doubts)
    status_counts[status] += 1
    rules.append({
        "key": key, "region": "US", "country": "United States", "segment": "food", "status": status,
        "max_limit": "", "conditions": C.clean(cond)[:500], "regulation": f"GRAS notice GRN {grn}",
        "annex_or_entry": f"GRN {grn}", "source_url": SRC_URL, "source_date": SRC_DATE, "source_file": SRC_FILE,
    })

C.write_csv(os.path.join(HERE, "ingredients.csv"), C.ING_HEADER, ingredients)
C.write_csv(os.path.join(HERE, "rules.csv"), C.RULE_HEADER, rules)

old = C.load_old_ingredients(lambda r: "gras_notices" in (r.get("source_file") or ""))
grn_key = lambda r: (re.search(r"GRN\s*(\d+)", r.get("source_ref", "") or "") or [None, ""])[1] if re.search(r"GRN\s*(\d+)", r.get("source_ref", "") or "") else ""
diff, stats = C.diff_rows(ingredients, old, "fda_gras", extra=[("grn_no", grn_key)])
C.write_diff(os.path.join(HERE, "diff.csv"), diff)

C.write_csv(os.path.join(HERE, "inventory.csv"), C.INV_HEADER, [[
    RAW, os.path.getsize(RAW), "", "FDA GRAS notices export (CSV text with preamble)",
    f"used: {len(ingredients)} notices"]])

with open(os.path.join(HERE, "report.md"), "w", encoding="utf-8") as f:
    f.write(f"""# FDA GRAS notices (refresh)

- Version: FDA page 'Last updated 12/15/2026'; downloaded 2026-12-15.
- URL: {SRC_URL} (XML service downloadxls&set=GRASNotices)
- Raw file sha256[:16]: {C.sha(RAW)}, size {os.path.getsize(RAW)} bytes

## Counts
- Notices (ingredients.csv): {len(ingredients)}; rules rows: {len(rules)} (all status 'other': a GRAS notice is not an approval).
- Old staging copy (us/ingredients.csv, source gras_notices): {len(old)} rows
- Diff: new {stats['new']}; changed {stats['changed']} (CAS differs; GRAS rows have no CAS); removed {stats['removed']}; matched unchanged {stats['matched_unchanged']}. Details in diff.csv.
- Note: 'removed' compares names only; a notice whose substance name was edited by FDA shows as removed plus new.

## Gaps
- Export has no CAS, UNII or E-number; intended use and FDA letter text are kept in conditions.
- Keys are lowercased substance names; duplicates get ' [GRN n]' suffix.
- GRN Part files are PDFs and were not downloaded.
""")
print("notices", len(ingredients), dict(status_counts), "diff", stats, "old", len(old))
