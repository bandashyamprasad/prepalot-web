"""Shared helpers for the refresh scripts; lives outside every raw folder."""
import csv, os, re, sys, hashlib, datetime

csv.field_size_limit(10**9)
BASE = os.environ["LR_STAGING"]
REFRESH = os.path.join(BASE, "refresh")
ING_HEADER = ["key","name","cas","ec","e_number_or_ins","inn","synonyms","segments","function",
              "source_file","source_ref","unii","inchikey","parent_or_form","source_url","source_date"]
RULE_HEADER = ["key","region","country","segment","status","max_limit","conditions","regulation",
               "annex_or_entry","source_url","source_date","source_file"]
INV_HEADER = ["path","size","duplicate_of","contents","rows_used_or_skip_reason"]
DIFF_HEADER = ["change","match_basis","source","name_new","name_old","cas_new","cas_old","unii_new","unii_old","note"]
CAS_RE = re.compile(r"^\d{2,7}-\d{2}-\d$")

def clean(s):
    s = re.sub(r"<[^>]+>", "", s or "")
    return re.sub(r"\s+", " ", s).strip()

def norm(s):
    s = clean(s).upper()
    s = re.sub(r"[^A-Z0-9]+", " ", s)
    return s.strip()

def cas_of(s):
    s = clean(s).strip('"').strip()
    return s if CAS_RE.match(s) else ""

def key_of(name):
    return clean(name).lower()

def write_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            w.writerow([r.get(h, "") for h in header] if isinstance(r, dict) else r)

def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]

def today():
    return datetime.date.today().isoformat()

def load_old_ingredients(filter_fn):
    """Old US staging ingredients rows where filter_fn(row) is True."""
    path = os.path.join(BASE, "us", "ingredients.csv")
    out = []
    with open(path, encoding="utf-8", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            if filter_fn(row):
                out.append(row)
    return out

def diff_rows(new_rows, old_rows, source_label, extra=None):
    """new_rows/old_rows: dicts with name, cas, ec, e_number_or_ins, unii, function.
    Returns (diff_list, stats). Match order: CAS (unique on both sides), EC/E-number, normalised name."""
    def idx(rows, fn):
        d = {}
        for r in rows:
            v = fn(r)
            if v:
                d.setdefault(v, []).append(r)
        return d
    keyfns = list(extra or []) + [
        ("cas", lambda r: cas_of(r.get("cas", ""))),
        ("e_number", lambda r: clean(r.get("e_number_or_ins", "")).upper()),
        ("name", lambda r: norm(r.get("name", ""))),
    ]
    matched_old = set()
    diff = []
    new_matched = 0
    indexes = {label: idx(old_rows, fn) for label, fn in keyfns}
    for r in new_rows:
        hit = None
        basis = ""
        for label, fn in keyfns:
            v = fn(r)
            if not v:
                continue
            cands = [o for o in indexes[label].get(v, []) if id(o) not in matched_old]
            if cands:
                hit = cands[0]
                basis = label
                break
        if hit is None:
            diff.append({"change": "new", "match_basis": "", "source": source_label, "name_new": r.get("name", ""),
                         "cas_new": r.get("cas", ""), "unii_new": r.get("unii", "")})
        else:
            matched_old.add(id(hit))
            new_matched += 1
            cn, co = cas_of(r.get("cas", "")), cas_of(hit.get("cas", ""))
            if cn and co and cn != co and basis != "source_ref":
                diff.append({"change": "changed", "match_basis": basis, "source": source_label,
                             "name_new": r.get("name", ""), "name_old": hit.get("name", ""),
                             "cas_new": r.get("cas", ""), "cas_old": hit.get("cas", ""),
                             "unii_new": r.get("unii", ""), "unii_old": hit.get("unii", ""),
                             "note": "matched on name/E-number but CAS differs"})
    for o in old_rows:
        if id(o) not in matched_old:
            diff.append({"change": "removed", "match_basis": "", "source": source_label, "name_old": o.get("name", ""),
                         "cas_old": o.get("cas", ""), "unii_old": o.get("unii", "")})
    stats = {"new": sum(1 for d in diff if d["change"] == "new"),
             "changed": sum(1 for d in diff if d["change"] == "changed"),
             "removed": sum(1 for d in diff if d["change"] == "removed"),
             "matched_unchanged": new_matched - sum(1 for d in diff if d["change"] == "changed")}
    return diff, stats

def write_diff(path, diff):
    write_csv(path, DIFF_HEADER, [{k: d.get(k, "") for k in DIFF_HEADER} for d in diff])
