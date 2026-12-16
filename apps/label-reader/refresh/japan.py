#!/usr/bin/env python3
"""Build Japan designated food additive refresh CSVs. Run: python -I build_japan.py (in the japan folder).
Source: raw/ffcr_post-11_designated_list.html = 指定添加物リスト（規則別表第1）, the list that the MHLW
index page (mhlw.go.jp ... syokuten/index.html) links to. It is hosted by the Japan Food Chemical Research
Foundation (ffcr.or.jp), not a government domain: secondary. Page states it is current to the amendment of 1 Mar 2024.
Name in English is used as the name/key; Japanese name goes to synonyms.
"""
import csv, html, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "raw", "ffcr_post-11_designated_list.html")
URL = "https://www.ffcr.or.jp/tenka/list/post-11.html"
MHLW = "https://www.mhlw.go.jp/stf/seisakunitsuite/bunya/kenkou_iryou/shokuhin/syokuten/index.html"
DATE = "2024-03-01"
ING_HDR = ["key","name","cas","ec","e_number_or_ins","inn","synonyms","segments","function","source_file","source_ref","unii","inchikey","parent_or_form","source_url","source_date"]
RUL_HDR = ["key","region","country","segment","status","max_limit","conditions","regulation","annex_or_entry","source_url","source_date","source_file"]
s = open(SRC, encoding="utf-8", errors="replace").read()
cells = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
          for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", s, re.S)]
items = [c for c in cells if len(c) >= 3 and c[0].isdigit()]
ing, rul, seen = [], [], set()
for num, jp, en in items:
    en = re.sub(r"\s+", " ", en.replace("_", "")).strip()
    en = re.sub(r"\(\s*", "(", en)
    k = en.lower()
    if not k or k in seen:
        k = (k + f" #{num}") if k else f"item {num}"
    seen.add(k)
    ing.append({"key": k, "name": en, "cas": "", "ec": "", "e_number_or_ins": "", "inn": "", "synonyms": jp,
                "segments": "food", "function": "designated food additive (Japan)", "source_file": "japan/raw/ffcr_post-11_designated_list.html",
                "source_ref": f"designated list no. {num}", "unii": "", "inchikey": "", "parent_or_form": "",
                "source_url": URL, "source_date": DATE})
    rul.append({"key": k, "region": "Japan", "country": "JP", "segment": "food", "status": "permitted", "max_limit": "",
                "conditions": "Designated food additive under Food Sanitation Act art. 12 (Rules Appendix 1); class entries may carry exceptions",
                "regulation": "Food Sanitation Act art. 12; Food Sanitation Act Enforcement Rules Appendix 1 (list copy)",
                "annex_or_entry": f"Designated list no. {num}", "source_url": URL, "source_date": DATE,
                "source_file": "japan/raw/ffcr_post-11_designated_list.html"})
def w(p, h, rs):
    with open(p, "w", newline="", encoding="utf-8") as f:
        x = csv.DictWriter(f, fieldnames=h, extrasaction="ignore"); x.writeheader(); x.writerows(rs)
w(os.path.join(HERE, "ingredients.csv"), ING_HDR, ing)
w(os.path.join(HERE, "rules.csv"), RUL_HDR, rul)
print("designated items", len(items), "rows written", len(ing))
