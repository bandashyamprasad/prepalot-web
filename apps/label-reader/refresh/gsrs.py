"""Parse the FDA UNII public download (2026-08-04 archive): UNII_Data zip (records) and UNIIs zip (names).
Writes ingredients.csv (all UNII records), diff.csv (new/removed UNIIs vs us/ingredients.csv), rules.csv (header only),
inventory.csv, report.md. Relationships (salt/ester/active moiety) are not in these public files: see report.
Run: python -I build_gsrs.py"""
import csv, io, os, sys, zipfile, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import common as C

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
DATA_ZIP = os.path.join(RAW, "UNII_Data.zip")
NAMES_ZIP = os.path.join(RAW, "UNIIs.zip")
SRC_URL = "https://precision.fda.gov/uniisearch/archive/latest/UNII_Data.zip"
SRC_DATE = "downloaded " + (os.environ.get("LR_DATE") or __import__("datetime").date.today().isoformat())

zd = zipfile.ZipFile(DATA_ZIP)
rec_name = next(n for n in zd.namelist() if n.startswith("UNII_Records"))
recs = list(csv.DictReader(io.TextIOWrapper(zd.open(rec_name), encoding="utf-8", errors="replace", newline=""), delimiter="\t"))

zn = zipfile.ZipFile(NAMES_ZIP)
names = collections.defaultdict(list)
disp = {}
for r in csv.DictReader(io.TextIOWrapper(zn.open(next(n for n in zn.namelist() if n.startswith("UNII_Names"))), encoding="utf-8", errors="replace", newline=""), delimiter="\t"):
    u = r.get("UNII", "")
    nm = C.clean(r.get("NAME", ""))
    if nm and len(names[u]) < 40 and nm not in names[u]:
        names[u].append(nm)

ingredients = []
seen = collections.Counter()
for r in recs:
    u = (r.get("UNII") or "").strip()
    dn = C.clean(r.get("DISPLAY_NAME", ""))
    if not u or not dn:
        continue
    key = C.key_of(dn)
    seen[key] += 1
    if seen[key] > 1:
        key = f"{key} [{u}]"
    syn = [s for s in names.get(u, []) if s != dn]
    ingredients.append({
        "key": key, "name": dn, "cas": C.cas_of(r.get("RN", "")), "ec": C.clean(r.get("EC", "")),
        "e_number_or_ins": "", "inn": "", "synonyms": "|".join(syn[:30]), "segments": "", "function": "",
        "source_file": rec_name, "source_ref": f"UNII:{u}", "unii": u, "inchikey": C.clean(r.get("INCHIKEY", "")),
        "parent_or_form": C.clean(r.get("SUBSTANCE_TYPE", "")), "source_url": SRC_URL, "source_date": SRC_DATE,
    })

C.write_csv(os.path.join(HERE, "ingredients.csv"), C.ING_HEADER, ingredients)
C.write_csv(os.path.join(HERE, "rules.csv"), C.RULE_HEADER, [])

# UNII-level diff against the old US staging copy
new_set = {r["unii"]: r for r in ingredients}
old_rows = C.load_old_ingredients(lambda r: (r.get("unii") or "").strip() != "")
old_set = {}
for o in old_rows:
    old_set.setdefault(o["unii"].strip(), o)
new_uniis = set(new_set)
old_uniis = set(old_set)
diff = []
for u in sorted(new_uniis - old_uniis):
    r = new_set[u]
    diff.append({"change": "new", "match_basis": "unii", "source": "gsrs_unii", "name_new": r["name"], "cas_new": r["cas"],
                 "unii_new": u})
for u in sorted(old_uniis - new_uniis):
    o = old_set[u]
    diff.append({"change": "removed", "match_basis": "unii", "source": "gsrs_unii", "name_old": o.get("name", ""),
                 "cas_old": o.get("cas", ""), "unii_old": u, "note": "UNII not in 2026-08-04 records"})
both = new_uniis & old_uniis
for u in sorted(both):
    cn, co = C.cas_of(new_set[u]["cas"]), C.cas_of(old_set[u].get("cas", ""))
    if cn and co and cn != co:
        diff.append({"change": "changed", "match_basis": "unii", "source": "gsrs_unii", "name_new": new_set[u]["name"],
                     "name_old": old_set[u].get("name", ""), "cas_new": cn, "cas_old": co, "unii_new": u, "unii_old": u,
                     "note": "same UNII, CAS differs"})
C.write_diff(os.path.join(HERE, "diff.csv"), diff)

inv = []
for p in [DATA_ZIP, NAMES_ZIP]:
    inv.append([p, os.path.getsize(p), "", "UNII public download archive 2026-08-04", "used"])
inv.append([os.path.join(RAW, "UNII_Records_4Aug2026.txt (inside zip)"), zd.getinfo(rec_name).file_size, "", "UNII records, tab-delimited", f"used: {len(recs)} rows"])
C.write_csv(os.path.join(HERE, "inventory.csv"), C.INV_HEADER, inv)

cnt = collections.Counter(d["change"] for d in diff)
with open(os.path.join(HERE, "report.md"), "w", encoding="utf-8") as f:
    f.write(f"""# GSRS / UNII public download (refresh)

- Version: UNII archive 2026-08-04 (latest on precision.fda.gov/uniisearch/archive at run time).
- URL: {SRC_URL} and UNIIs_20260804.zip (names). Downloaded 2026-12-16 (zip sizes in inventory.csv).
- Records: {len(recs)} UNII rows; ingredients.csv has {len(ingredients)} rows (names with duplicates suffixed [UNII]).
- Old staging copy (us/ingredients.csv): {len(old_uniis)} distinct UNIIs.
- Diff by UNII: new {cnt.get('new', 0)}, removed {cnt.get('removed', 0)}, changed (CAS differs) {cnt.get('changed', 0)}. Details in diff.csv.
- Relationships (salt/ester/active moiety): NOT FOUND. The public UNII_Data and UNIIs zips contain only records, names and legacy UNIIs. The full GSRS dump (gsrs.ncats.nih.gov download page) is a JavaScript download and was not fetched, so refresh\\gsrs\\relationships.csv was not written.
- Rules: none (identity source). Segments and functions are blank by design.
- Synonyms: up to 30 names per UNII from UNIIs zip.
""")
print("records", len(recs), "ingredients", len(ingredients), "old unii", len(old_uniis), dict(cnt))
