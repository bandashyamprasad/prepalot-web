"""Download the official sources that can be fetched unattended and rebuild their staging extracts.
Each source is all-or-nothing: if the download or parse fails, or the row counts jump (over 10% fewer or 15% more than last time),
the previous extract (from the private snapshot) stays. Downloads are untrusted data: the builder is run with -I
from a copy that lives outside the raw folder.
  python refresh.py STAGING_DIR"""
import csv, datetime, gzip, json, os, re, shutil, subprocess, sys, time, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent / "refresh"
UA = "Mozilla/5.0 (compatible; data-refresh)"
TODAY = datetime.date.today().isoformat()
csv.field_size_limit(10**9)


def fetch(url, path=None, headers=None, tries=3, minimum=1000):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=240) as r:
                data = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    data = gzip.decompress(data)
            if len(data) < minimum:
                raise IOError("short answer: %d bytes" % len(data))
            if path:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            return data
        except Exception as e:
            last = e
            time.sleep(10 * (i + 1))
    raise IOError("%s: %s" % (url, last))


def ecfr(st, raw):
    titles = json.loads(fetch("https://www.ecfr.gov/api/versioner/v1/titles.json"))["titles"]
    date = next(t for t in titles if t["number"] == 21)["up_to_date_as_of"]
    got = 0
    for p in [70, 71, 72, 73, 74, 81, 82] + list(range(170, 190)):
        try:
            fetch(f"https://www.ecfr.gov/api/versioner/v1/full/{date}/title-21.xml?part={p}", raw["ecfr"] / f"part{p}.xml",
                  {"Accept-Encoding": "gzip"}, tries=2)
            got += 1
        except IOError as e:
            if "404" not in str(e):
                raise
    print("ecfr parts", got, date)
    return {"LR_ECFR_DATE": date}


def latest_celex(base):
    q = ('SELECT DISTINCT ?c WHERE { ?w <http://publications.europa.eu/ontology/cdm#resource_legal_id_celex> ?c . '
         'FILTER(STRSTARTS(STR(?c), "%s-")) } ORDER BY DESC(STR(?c)) LIMIT 4' % base)
    url = "https://publications.europa.eu/webapi/rdf/sparql?" + urllib.parse.urlencode(
        {"query": q, "format": "application/sparql-results+json"})
    return [b["c"]["value"] for b in json.loads(fetch(url, minimum=20))["results"]["bindings"]]


def eu_cellar(st, raw):
    env = {}
    for num, base, folder in (("1223", "02009R1223", "eu_annexes"), ("1333", "02008R1333", "eu_food"),
                              ("1334", "02008R1334", "eu_food"), ("2470", "02017R2470", "eu_food")):
        for celex in latest_celex(base):
            name = f"cons_{num}_{celex}.xhtml" if num == "1223" else f"cons_{base[1:]}_{celex}.xhtml"
            try:
                fetch("https://publications.europa.eu/resource/celex/" + celex, raw[folder] / name,
                      {"Accept": "application/xhtml+xml", "Accept-Language": "en"}, tries=2, minimum=200000)
            except IOError:
                continue
            env["LR_CELEX_" + num] = celex
            print("celex", celex)
            break
        else:
            raise IOError("no consolidated text for " + base)
    return env


def fda_export(folder, dataset, name):
    def run(st, raw):
        fetch("https://hfpappexternal.fda.gov/scripts/fdcc/cfc/XMLService.cfc?method=downloadxls&set=" + dataset,
              raw[folder] / name, minimum=50000)
        return {}
    return run


def gsrs(st, raw):
    for z in ("UNII_Data.zip", "UNIIs.zip"):
        fetch("https://precision.fda.gov/uniisearch/archive/latest/" + z, raw["gsrs"] / z, minimum=1000000)
    return {}


def fssai(st, raw):
    base = "https://fssai.gov.in/upload/uploadfiles/files/"
    fetch(base + "Chapter%203_Substances_added_to_food.pdf", raw["fssai"] / "Chapter3_v3_2025-07.pdf", minimum=500000)
    fetch(base + "Appendix%20A(3).pdf", raw["fssai"] / "Appendix_A_v3_2025-08-01.pdf", minimum=500000)
    return {}


def japan(st, raw):
    fetch("https://www.ffcr.or.jp/tenka/list/post-11.html", raw["japan"] / "ffcr_post-11_designated_list.html", minimum=30000)
    return {}


def eu_feed(st, raw):
    """EU Catalogue of feed materials: the latest consolidated text of Regulation (EU) No 68/2013."""
    for celex in latest_celex("02013R0068"):
        try:
            fetch("https://publications.europa.eu/resource/celex/" + celex, raw["eu_feed"] / ("cons_%s.xhtml" % celex),
                  {"Accept": "application/xhtml+xml", "Accept-Language": "en"}, tries=2, minimum=200000)
        except IOError:
            continue
        print("celex", celex)
        return {}
    raise IOError("no consolidated text for 02013R0068")


def petfood(st, raw):
    fetch("https://www.vet.cornell.edu/hospitals/pharmacy/consumer-clinical-care-guidelines-animals/small-animal-toxins",
          raw["petfood"] / "cornell_small_animal_toxins.html", minimum=30000)
    return {}


# name: (folders written, builder script, downloader)
SOURCES = {
    "ecfr": (["ecfr"], "ecfr.py", ecfr),
    "eu_law": (["eu_annexes", "eu_food"], "eu_cellar.py", eu_cellar),
    "fda_food_substances": (["fda_food_substances"], "fda_food_substances.py",
                            fda_export("fda_food_substances", "FoodSubstances", "food_substances.xls")),
    "fda_gras": (["fda_gras"], "fda_gras.py", fda_export("fda_gras", "GRASNotices", "grn_inventory.xls")),
    "fda_colors": (["fda_colors"], "fda_colors.py", fda_export("fda_colors", "ColorAdditives", "ColorAdditives.csv")),
    "gsrs_unii": (["gsrs"], "gsrs.py", gsrs),
    "fssai": (["fssai"], "fssai.py", fssai),
    "japan": (["japan"], "japan.py", japan),
    "petfood": (["petfood"], "petfood.py", petfood),
    "eu_feed": (["eu_feed"], "eu_feed.py", eu_feed),
}


def rows(folder):
    out = []
    for f in ("ingredients.csv", "rules.csv"):
        p = folder / f
        if p.exists():
            with open(p, encoding="utf-8-sig", errors="replace", newline="") as h:
                out.append(sum(1 for _ in csv.DictReader(h)))
        else:
            out.append(0)
    return out


def main(staging):
    ref = staging / "refresh"
    result = {}
    shutil.copy(HERE / "common.py", ref / "common.py")
    only = [x for x in os.environ.get("LR_ONLY_SOURCES", "").split(",") if x]  # a one-off run of just these sources
    for name, (folders, script, download) in SOURCES.items():
        if only and name not in only:
            continue
        keep = staging.parent / "keep" / name
        shutil.rmtree(keep, ignore_errors=True)
        before = {}
        for f in folders:
            (ref / f).mkdir(parents=True, exist_ok=True)
            shutil.copytree(ref / f, keep / f)
            before[f] = rows(ref / f)
        try:
            raw = {f: ref / f / "raw" for f in folders}
            for d in raw.values():
                shutil.rmtree(d, ignore_errors=True)
                d.mkdir(parents=True)
            env = dict(os.environ, LR_STAGING=str(staging), **download(staging, raw))
            run = ref / folders[0] / "build.py"
            shutil.copy(HERE / script, run)
            subprocess.run([sys.executable, "-I", str(run)], cwd=ref / folders[0], env=env, check=True, timeout=1200)
            for f in folders:
                after = rows(ref / f)
                if any(b and (a < 0.9 * b or a > 1.15 * b) for a, b in zip(after, before[f])):
                    raise ValueError("%s: row counts changed too much, %s to %s" % (f, before[f], after))
                if not (ref / f / "report.md").exists():
                    (ref / f / "report.md").write_text("built " + TODAY, encoding="utf-8")
                print(name, f, "ingredients/rules", before[f], "->", after)
            result[name] = "refreshed " + TODAY
        except Exception as e:
            print(name, "NOT refreshed:", e)
            for f in folders:
                shutil.rmtree(ref / f, ignore_errors=True)
                shutil.copytree(keep / f, ref / f)
            result[name] = "kept previous (%s)" % type(e).__name__
        for f in folders:
            shutil.rmtree(ref / f / "raw", ignore_errors=True)
    (staging.parent / "refresh_result.json").write_text(json.dumps(result), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
