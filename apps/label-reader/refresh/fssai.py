#!/usr/bin/env python3
"""Build FSSAI additive refresh CSVs from official PDFs already saved in raw\\.
Run: python -I build_fssai.py  (from the fssai folder). Reads raw\\ only; writes CSVs here.
Sources (official FSSAI compendium PDFs, downloaded by curl in this refresh):
  raw\\Chapter3_v3_2025-07.pdf      Chapter 3 Substances added to food (Version 3, 07.05.2025)
  raw\\Appendix_A_v3_2025-08-01.pdf Appendix A (Version 3, 01.08.2025)
"""
import csv, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
CH3_PDF = os.path.join(RAW, "Chapter3_v3_2025-07.pdf")
APA_PDF = os.path.join(RAW, "Appendix_A_v3_2025-08-01.pdf")
CH3_URL = "https://fssai.gov.in/upload/uploadfiles/files/Chapter%203_Substances_added_to_food.pdf"
APA_URL = "https://fssai.gov.in/upload/uploadfiles/files/Appendix%20A(3).pdf"
CH3_DATE = "2025-05-07"
APA_DATE = "2025-08-01"
REG_APA = "FSSAI FSS (Food Products Standards and Food Additives) Regulations, Appendix A v3 (01.08.2025)"
REG_CH3 = "FSSAI FSS (Food Products Standards and Food Additives) Regulations, Chapter 3 v3 (07.05.2025)"

ING_HDR = ["key", "name", "cas", "ec", "e_number_or_ins", "inn", "synonyms", "segments", "function",
           "source_file", "source_ref", "unii", "inchikey", "parent_or_form", "source_url", "source_date"]
RUL_HDR = ["key", "region", "country", "segment", "status", "max_limit", "conditions", "regulation",
           "annex_or_entry", "source_url", "source_date", "source_file"]


def pdf_text(pdf):
    out = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", check=True)
    return out.stdout.splitlines()


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip(" .:;,")


def key_of(name):
    return clean(name).lower()


# ---------- Chapter 3: monographs (identity: name, INS, CAS, chemical name) ----------
def parse_ch3():
    lines = pdf_text(CH3_PDF)
    rows = {}
    for i, ln in enumerate(lines):
        m = re.match(r"\s*Common Name\s{2,}(.+)$", ln)
        if not m:
            continue
        name = clean(m.group(1))
        ins = cas = chem = ""
        for j in range(i + 1, min(i + 30, len(lines))):
            t = lines[j]
            if re.match(r"\s*Common Name\s{2,}", t):
                break
            mm = re.match(r"\s*INS No\.?\s+(\S.*)$", t)
            if mm and not ins:
                ins = clean(mm.group(1))
            mm = re.match(r"\s*C\.?A\.?S\.? No\.?\s+(\S.*)$", t)
            if mm and not cas:
                cas = clean(mm.group(1)).split()[0]
            mm = re.match(r"\s*Chemical Name\s{2,}(.+)$", t)
            if mm and not chem:
                chem = clean(mm.group(1))
        k = key_of(name)
        if not k or k in rows:
            continue
        rows[k] = {
            "key": k, "name": name, "cas": cas, "ec": "", "e_number_or_ins": ins, "inn": "",
            "synonyms": chem if chem and chem.lower() != name.lower() else "",
            "segments": "food", "function": "", "source_file": "fssai/raw/Chapter3_v3_2025-07.pdf",
            "source_ref": f"Chapter 3 text line {i + 1}", "unii": "", "inchikey": "",
            "parent_or_form": "", "source_url": CH3_URL, "source_date": CH3_DATE,
        }
    return list(rows.values())


# ---------- Appendix A Part IV: use levels by food category (best effort) ----------
LEVEL_RE = re.compile(r"(GMP|\d[\d,\.]*\s*(?:mg/kg|g/kg|mg/L|g/L|ppm|%))")
INS_RE = re.compile(r"(?<![\d,\.])(\d{2,4}[a-z]?(?:\((?:i{1,3}|iv|v)\))?)(?![\d,\.])(?!\s*(?:mg/kg|g/kg|ppm|mg/L|g/L|%))")
CAT_RE = re.compile(r"^\s*(\d{1,2}\.\d+(?:\.\d+){0,3})\b")
TABLE_RE = re.compile(r"^\s*Table\s+(\d+)\s*$")


def parse_appendix_a():
    lines = pdf_text(APA_PDF)
    start = next(i for i, l in enumerate(lines) if re.match(r"\s*IV\. USE OF FOOD ADDITIVES", l))
    rules, seen, dropped = [], set(), []
    table, cat = "", ""
    for ln in lines[start:]:
        mt = TABLE_RE.match(ln)
        if mt:
            table = mt.group(1)
            continue
        mc = CAT_RE.match(ln)
        if mc:
            cat = mc.group(1)
        if not LEVEL_RE.search(ln):
            continue
        if re.search(r"Version \d|come into force", ln):
            continue
        lv = LEVEL_RE.search(ln)
        level = clean(lv.group(1))
        head = ln[:lv.start()]
        im = INS_RE.search(head)
        ins = im.group(1) if im else ""
        name_part = head[:im.start()] if im else head
        name = clean(re.sub(r"\s{2,}", " ", name_part))
        name = re.sub(r"^\d{1,2}\.\d+(?:\.\d+){0,3}\s+", "", name)
        name = clean(name.strip("-"))
        if not name or len(name) < 3 or not re.search(r"[A-Za-z]{3}", name):
            continue
        # High-confidence filter: the two-column table layout splits names across lines, so keep only
        # rows whose name is a clean phrase and whose INS number was found on the same line.
        if not ins or not re.fullmatch(r"[A-Za-z][A-Za-z\-\s,'()/]{3,}", name) or \
                re.match(r"(?i)(and|or|of|the|with|in|for|to|sport|products?|energ)\b", name) or \
                re.search(r"(?i)categ|system|level|maximum|recommen|additive|food|note|table|version", name):
            dropped.append(name)
            continue
        status = "permitted" if level.upper() == "GMP" else "restricted"
        cond = f"INS {ins}"
        k = (key_of(name), table, cat, level)
        if k in seen:
            continue
        seen.add(k)
        rules.append({
            "key": key_of(name), "region": "IN", "country": "IN", "segment": "food", "status": status,
            "max_limit": "" if level.upper() == "GMP" else level, "conditions": cond,
            "regulation": REG_APA, "annex_or_entry": f"Table {table or '?'}; category {cat or '?'}",
            "source_url": APA_URL, "source_date": APA_DATE, "source_file": "fssai/raw/Appendix_A_v3_2025-08-01.pdf",
            "_ins": ins,
        })
    print("appendix A rows dropped as unclean:", len(dropped))
    return rules


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def main():
    ing = parse_ch3()
    rules = parse_appendix_a()
    # Ingredients from Appendix A rules that are not monographs: identity only, from the INS on the rule row
    have = {r["key"] for r in ing}
    for r in rules:
        if r["key"] not in have:
            have.add(r["key"])
            ing.append({"key": r["key"], "name": r["key"], "cas": "", "ec": "", "e_number_or_ins": r["_ins"],
                        "inn": "", "synonyms": "", "segments": "food", "function": "",
                        "source_file": r["source_file"], "source_ref": r["annex_or_entry"], "unii": "",
                        "inchikey": "", "parent_or_form": "", "source_url": APA_URL, "source_date": APA_DATE})
    write_csv(os.path.join(HERE, "ingredients.csv"), ING_HDR, sorted(ing, key=lambda r: r["key"]))
    write_csv(os.path.join(HERE, "rules.csv"), RUL_HDR, rules)
    print("ingredients", len(ing), "rules", len(rules), "ch3 monographs", sum(1 for r in ing if r["source_file"].endswith("Chapter3_v3_2025-07.pdf")))


if __name__ == "__main__":
    sys.exit(main())
