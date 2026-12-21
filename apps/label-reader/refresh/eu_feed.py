#!/usr/bin/env python3
"""EU Catalogue of feed materials (Commission Regulation (EU) No 68/2013, consolidated text from the Publications Office).
One ingredient row per catalogue entry: segment petfood (the catalogue lists what dogs, cats and other animals are fed), NO rules.
Names are kept in the catalogue's own wording; text in square brackets and slash alternatives become synonyms.
Reuse: EU legal texts may be reused with attribution (Commission Decision 2011/833/EU), (c) European Union, https://eur-lex.europa.eu/.
Run by refresh.py from refresh/eu_feed (LR_STAGING set, raw/ holds the downloaded XHTML)."""
import glob, html, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)) + "/..")
from common import ING_HEADER, write_csv, clean  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
files = sorted(glob.glob(os.path.join(HERE, "raw", "cons_*.xhtml")))
if not files:
    raise SystemExit("no catalogue text downloaded")
path = files[-1]
celex = re.search(r"(02013R0068-\d{8})", path).group(1)
date = celex[-8:]
date = "%s-%s-%s" % (date[:4], date[4:6], date[6:])
s = open(path, encoding="utf-8", errors="replace").read()
URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:" + celex


def txt(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def names_of(raw):
    n = re.sub(r"\s*\(\s*\d{1,3}\s*\)", "", raw)  # footnote markers such as "( 26 )"
    n = re.sub(r"\s+,", ",", re.sub(r"\s+", " ", n)).strip()
    syn = []
    for m in re.findall(r"\[([^\]]+)\]", n):
        syn.append(m.strip())
    main = re.sub(r"\s*\[[^\]]*\]", "", n).strip()
    if "/" in main:
        parts = [p.strip() for p in main.split("/") if p.strip()]
        main, syn = parts[0], syn + parts[1:]
    main = re.sub(r"^\((.+?)\)\s+", r"\1 ", main)  # "(Sugar) beet molasses" -> "Sugar beet molasses"
    syn = [re.sub(r"\s+,", ",", x) for x in syn]
    return main, [x for x in dict.fromkeys(syn) if x and x.lower() != main.lower()]


rows, seen = [], set()
for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", s, re.S):
    cells = [txt(c) for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", tr, re.S)]
    if len(cells) < 2 or not re.match(r"^\d+(\.\d+)+$", cells[0]) or not cells[1]:
        continue
    num, (name, syn) = cells[0], names_of(cells[1])
    key = clean(name).lower()
    if not key or key in seen:
        continue
    seen.add(key)
    rows.append(dict(key=key, name=name, synonyms="|".join(syn), segments="petfood", function="feed material (EU catalogue)",
                     source_file="cellar " + celex + " consolidated", source_ref="Reg. 68/2013 entry " + num, source_url=URL, source_date=date))
write_csv(os.path.join(os.getcwd(), "ingredients.csv"), ING_HEADER, rows)
open(os.path.join(os.getcwd(), "report.md"), "w", encoding="utf-8").write(
    "# EU catalogue of feed materials\n\nSource: Regulation (EU) No 68/2013, consolidated text %s (Publications Office, reuse with attribution, Decision 2011/833/EU).\n"
    "%d materials, segment petfood, no rules (recognised, nothing to grade).\n" % (celex, len(rows)))
print("eu_feed", len(rows), celex)
