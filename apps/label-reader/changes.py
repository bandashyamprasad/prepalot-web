"""Daily watcher for rule changes (bans, new permissions, limit changes) for the IngreSense app.
Run by .github/workflows/apps-ingresense-changes.yml. Reads only official sources it can really fetch:
  United States: Federal Register (FDA final rules about food, colour additives and cosmetics)
  European Union: EUR-Lex through the Publications Office (acts that amend the food additive, flavouring and cosmetics regulations)
  India: FSSAI publishes notifications on a page that needs a browser, so only the two compendium PDFs are watched, and a change
         there goes to the review file, never to the live feed.
Nothing is invented: a feed item needs an official title, a date and a link. The words in the feed come from fixed templates.
Items whose meaning is unclear go to a private review file instead of the live feed. Output (small JSON) goes to R2 bucket
label-reader-data as changes.json (live) and private/ (review file, state, dated copies). This repository is public: only counts are printed.
  python changes.py            normal run (needs R2 keys)
  python changes.py --local DIR   no R2: read and write files in DIR (testing)"""
import datetime, hashlib, json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

UA = "ingresense-changes-watch"
TODAY = datetime.date.today()
WINDOW_DAYS = 365
FEED, REVIEW, STATE, OVERRIDES = "changes.json", "private/changes_review.json", "private/changes_state.json", "private/changes_overrides.json"
LABEL = {"banned": "No longer allowed", "permitted": "Newly allowed or added to an approved list",
         "limit": "Conditions or limits for use changed", "changed": "Rule changed (open the source for the details)"}
REGION_NAME = {"US": "United States", "EU": "European Union", "IN": "India"}
# additive, colour and cosmetic parts of 21 CFR (standards of identity, parts 130 to 169, are not ingredient safety rules)
US_PARTS = {"70", "71", "73", "74", "81", "82", "700", "701", "710", "720", "730", "740"} | {str(n) for n in range(170, 190)}
BAD_NAME = re.compile(r"as regards|certain|classified|specification|response|objection|reduce|hearing|petition|request|\bto\b|standard", re.I)
SKIP_TITLE = re.compile(r"change of address|request for comments|information collection|public meeting|extension of comment|"
                        r"reopening of|notice of availability", re.I)


def get(url, headers=None, method="GET", tries=3, timeout=90):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, method=method, headers={"User-Agent": UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read() if method == "GET" else dict(r.headers)
        except Exception as e:
            last = e
            time.sleep(5 * (i + 1))
    raise IOError("%s: %s" % (urllib.parse.urlsplit(url).netloc, type(last).__name__))


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


def short(s, n=220):
    s = clean(s)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


# ---------- naming ----------
INS = re.compile(r"\bE ?(\d{3,4}[a-z]?)\b")


def ins_codes(text):
    return sorted({"E" + m for m in INS.findall(text)})


def names_eu(title):
    """ingredient names named in an EU title: 'carrageenan (E 407), locust bean gum (E 410)' and 'use of X, Y and Z in ...'"""
    names = [clean(n).strip(",; ") for n in re.findall(r"([A-Za-z][A-Za-z0-9\-’' ,]*?) \(E ?\d{3,4}[a-z]?\)", title)]
    names = [re.sub(r"^.*\b(?:use of|inclusion of|and|the)\s+", "", n, flags=re.I) for n in names]
    if not names:
        m = re.search(r"as regards (?:the )?(?:use|inclusion) (?:of |in cosmetic products of )?(?:certain substances|(.+?))(?: in | as | \(|$)", title)
        if m and m.group(1):
            names = [clean(x) for x in re.split(r",| and ", m.group(1)) if clean(x)]
    return [n.lower() for n in names if 2 < len(n) < 70 and not BAD_NAME.search(n)][:8]


def names_us(title):
    """the substance named after a semicolon ('Listing of Color Additives Exempt From Certification; Spirulina Extract; Delay of Effective Date')
    or after 'Use of' ('Revocation of the Color Additive Listing for Use of Orange B on Casings')"""
    cand = []
    for seg in title.split(";")[1:]:
        seg = seg.strip()
        if seg and len(seg) < 70 and not re.search(r"effective date|confirmation|delay|stay|amendment|petition|final rule|response|objection|technical|correction", seg, re.I):
            cand.append(seg)
            break
    m2 = re.search(r"\bUse of ([A-Z][^,;]*?)(?: (?:on|in|as|for|from|to)\b|[;,]|$)", title)
    if m2:
        cand.append(m2.group(1))
    return [clean(c).lower() for c in cand if 2 < len(c) < 70 and not BAD_NAME.search(c)][:2]


# ---------- what kind of change a title announces (words only; unclear titles stay "changed") ----------
def classify_us(title):
    t = title.lower()
    if re.search(r"\b(revocation|revoking|revoke|removal|removing|delisting|withdrawal|prohibit\w*|banning)\b", t) and \
            re.search(r"listing|authorization|approval|use of|additive|substance|provision|permitted", t):
        return "banned"
    if re.search(r"listing of color additives|safe use of|to provide for|approval of|authoriz", t):
        return "permitted"
    if re.search(r"\b(level|limit|maximum|tolerance|increase|reduc\w+|lower\w*|specification|concentration)\b", t):
        return "limit"
    return "changed"


def classify_eu(title, base):
    """base is the CELEX number of the regulation the act amends: 32008R1333 additives, 32008R1334 flavourings, 32009R1223 cosmetics"""
    t = title.lower()
    annexes = re.findall(r"annex(?:es)? ([ivx]+(?:(?:,| and) [ivx]+)*)", t)
    if re.search(r"withdraw|no longer|phas(?:e|ing) out|prohibit|\bban(?:ning)?\b|remov(?:e|al|ing)|delet(?:e|ion|ing)", t):
        return "banned"
    if base == "32008R1334" and "inclusion of" in t:
        return "permitted"
    if base == "32009R1223" and annexes and set(re.findall(r"[ivx]+", annexes[0])) == {"iii"}:
        return "limit"
    if base == "32008R1333" and "as regards the use of" in t:
        return "limit"
    return "changed"


# "confirmed" = the title says so in so many words, so the app may change an ingredient's colour and score from it.
# Everything else (limits, unclear changes) is shown as a dated note only.
SURE_BAN_US = re.compile(r"\b(revocation|revoking|revoke|delisting)\b.*\b(listing|authorization|approval)\b|\bdelisting\b", re.I)
SURE_OK_US = re.compile(r"listing of color additives|safe use of|to provide for", re.I)
NOT_FINAL_US = re.compile(r"delay|stay of|postpone|withdrawal of (?:the )?(?:petition|rule)|proposed", re.I)
SURE_BAN_EU = re.compile(r"withdraw\w* (?:of )?(?:the )?authori[sz]ation|no longer (?:be )?(?:authori[sz]ed|permitted|used)|prohibit\w*|(?:deletion|removal) of .* from", re.I)
SURE_OK_EU = re.compile(r"inclusion of .* in the union list|authori[sz]ing the use of", re.I)


def confirmed(region, kind, title, names, ins):
    if kind not in ("banned", "permitted") or not (names or ins):
        return False
    if region == "US":
        return not NOT_FINAL_US.search(title) and bool(SURE_BAN_US.search(title) if kind == "banned" else SURE_OK_US.search(title))
    if region == "EU":
        return bool(SURE_BAN_EU.search(title) if kind == "banned" else SURE_OK_EU.search(title))
    return region == "IN" and kind == "banned"


# ---------- sources ----------
def us_items(since):
    out, review = {}, []
    for term in ("food additive", "color additive", "generally recognized as safe", "cosmetic"):
        q = [("per_page", "100"), ("order", "newest"), ("conditions[agencies][]", "food-and-drug-administration"),
             ("conditions[type][]", "RULE"), ("conditions[publication_date][gte]", since.isoformat()),
             ("conditions[term]", '"%s"' % term)] + [("fields[]", f) for f in
             ("title", "publication_date", "html_url", "citation", "cfr_references", "document_number", "effective_on")]
        page = 1
        while page <= 5:
            data = json.loads(get("https://www.federalregister.gov/api/v1/documents.json?" + urllib.parse.urlencode(q + [("page", str(page))])))
            for d in data.get("results", []):
                out[d["document_number"]] = d
            if page >= data.get("total_pages", 1):
                break
            page += 1
    items = []
    for n, d in out.items():
        title = clean(d["title"])
        parts = {str(r.get("part")) for r in d.get("cfr_references") or [] if r.get("title") == 21}
        if SKIP_TITLE.search(title):
            continue
        if re.search(r"petition|response to objections|request to amend|request for", title, re.I):
            review.append({"id": "fr-" + n, "reason": "Petition or procedural notice, not a rule change yet", "title": short(title), "url": d["html_url"], "date": d["publication_date"]})
            continue
        if not parts & US_PARTS:
            if re.search(r"additive|GRAS|cosmetic", title, re.I) and not parts & {str(x) for x in range(101, 170)} and not parts & {str(x) for x in range(500, 600)}:
                review.append({"id": "fr-" + n, "reason": "FDA rule with no food or cosmetic part in its CFR references", "title": short(title), "url": d["html_url"], "date": d["publication_date"]})
            continue
        kind = classify_us(title)
        nm = names_us(title)
        items.append({"id": "fr-" + n, "kind": kind, "region": "US", "date": d["publication_date"], "title": short(title),
                      "confirmed": confirmed("US", kind, title, nm, []), "names": nm, "ins": [], "url": d["html_url"], "source": "Federal Register", "ref": d.get("citation") or "",
                      "effective": d.get("effective_on") or ""})
    return items, review


def eu_items(since):
    q = '''PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
SELECT ?c ?d ?t ?base WHERE {
 ?w cdm:resource_legal_id_celex ?c . ?w cdm:work_date_document ?d .
 ?w cdm:resource_legal_amends_resource_legal ?x . ?x cdm:resource_legal_id_celex ?base .
 FILTER(STR(?base) IN ("32008R1333","32009R1223","32008R1334"))
 FILTER(?d >= "%s"^^xsd:date)
 ?e cdm:expression_belongs_to_work ?w .
 ?e cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> .
 ?e cdm:expression_title ?t . } ORDER BY DESC(?d) LIMIT 200''' % since.isoformat()
    url = "https://publications.europa.eu/webapi/rdf/sparql?" + urllib.parse.urlencode({"query": q, "format": "application/sparql-results+json"})
    rows = json.loads(get(url))["results"]["bindings"]
    items, review, seen = [], [], set()
    for b in rows:
        celex, date, title, base = b["c"]["value"], b["d"]["value"][:10], clean(b["t"]["value"]), b["base"]["value"]
        if celex in seen:
            continue
        seen.add(celex)
        t = title.lower()
        kind = classify_eu(title, base)
        m = re.match(r"commission (?:implementing |delegated )?regulation \(eu\) (\d{4}/\d+)", t)
        ref = "Regulation (EU) " + m.group(1) if m else "EU act " + celex
        nm = names_eu(title)
        if re.search(r"correct(?:ing)? (?:the )?(?:german|french|\w+ language version)", t) and not nm:
            review.append({"id": "eu-" + celex, "reason": "EU act is a language correction", "title": short(title), "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:" + celex, "date": date})
            continue
        items.append({"id": "eu-" + celex, "kind": kind, "region": "EU", "date": date, "title": short(title),
                      "confirmed": confirmed("EU", kind, title, nm, ins_codes(title)), "names": nm, "ins": ins_codes(title), "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:" + celex,
                      "source": "EUR-Lex", "ref": ref, "effective": ""})
    return items, review


FSSAI_DOCS = {"Chapter 3, substances added to food": "https://fssai.gov.in/upload/uploadfiles/files/Chapter%203_Substances_added_to_food.pdf",
              "Appendix A, food additives": "https://fssai.gov.in/upload/uploadfiles/files/Appendix%20A(3).pdf"}


FSSAI = "https://www.fssai.gov.in"
NOTICE = re.compile(r'\{title:"((?:[^"\\]|\\.)*)",date:"(\d\d-\d\d-\d{4})?",size:"[^"]*",file:"[^"]*",href:"([^"]*)",commentsUrl:(?:null|"[^"]*")\}')
ROUTINE = re.compile(r"NABL|food safety officer|food analyst|advisory committee|accredited|recogni[sz]ed (?:food )?(?:testing )?laborator|appointment|designat", re.I)


def classify_in(title):
    """None = the title does not clearly say. Only ban/prohibit, omission and limit are named as such; everything else stays for review."""
    t = title.lower()  # a regulation that is merely NAMED "Prohibition and Restrictions on Sales" is not a ban by itself
    if re.search(r"\b(ban|banned|prohibited|prohibits|prohibiting)\b", t):
        return "banned"
    if re.search(r"\bomi(?:t|ssion|tted)\b", t):
        return "changed"
    if re.search(r"\blimits?\b", t):
        return "limit"
    return None


def parse_notices(js):
    out = []
    for title, date, href in NOTICE.findall(js):
        if not date or not href.startswith("/docs/"):
            continue
        d = datetime.datetime.strptime(date, "%d-%m-%Y").date()
        out.append({"title": clean(title), "date": d.isoformat(), "url": FSSAI + urllib.parse.quote(href, safe="/%")})
    return out


def in_items(since):
    """FSSAI's notifications page is a script-driven page whose list is inside its page script, so it is read from there (3 gentle requests,
    robots.txt allows it). Draft notices (for comment) are not rules and are skipped."""
    html = get(FSSAI + "/notifications.php", tries=2, timeout=25).decode("utf-8", "replace")
    main = re.search(r'src="(/assets/index-[\w-]+\.js)"', html)
    if not main:
        raise IOError("fssai: page layout changed")
    time.sleep(2)
    chunk = re.search(r"assets/(Notifications-[\w-]+\.js)", get(FSSAI + main.group(1), tries=2, timeout=25).decode("utf-8", "replace"))
    if not chunk:
        raise IOError("fssai: notices script not found")
    time.sleep(2)
    notices = parse_notices(get(FSSAI + "/assets/" + chunk.group(1), tries=2, timeout=40).decode("utf-8", "replace"))
    if len(notices) < 100:
        raise IOError("fssai: list looks wrong (%d notices)" % len(notices))
    items, review = [], []
    for n in notices:
        if n["date"] < since.isoformat() or re.match(r"(proposed )?draft", n["title"], re.I):
            continue
        nid = "in-" + hashlib.sha1(n["url"].encode()).hexdigest()[:10]
        kind = classify_in(n["title"])
        if kind:
            items.append({"id": nid, "kind": kind, "region": "IN", "date": n["date"], "title": short(n["title"]), "confirmed": confirmed("IN", kind, n["title"], [], ins_codes(n["title"])),
                          "names": [], "ins": ins_codes(n["title"]),
                          "url": n["url"], "source": "FSSAI", "ref": "FSSAI notification", "effective": ""})
        elif not ROUTINE.search(n["title"]):
            review.append({"id": nid, "reason": "FSSAI notice: the title does not clearly say ban, omission or limit. Read it and add it by hand if it matters",
                           "title": short(n["title"]), "url": n["url"], "date": n["date"]})
    return items, review


def fssai_watch(state):
    seen, review, now = state.get("fssai", {}), [], {}
    for name, url in FSSAI_DOCS.items():
        h = get(url, method="HEAD", tries=2, timeout=25)
        sig = "|".join(str(h.get(k, "")) for k in ("Content-Length", "Last-Modified", "ETag"))
        now[name] = sig
        if name in seen and seen[name] != sig:
            review.append({"id": "in-" + hashlib.sha1((name + sig).encode()).hexdigest()[:10], "reason": "FSSAI document changed on the website. Read it, then add the change by hand if it matters",
                           "title": "FSSAI: " + name, "url": url, "date": TODAY.isoformat()})
    return now, review


# ---------- run ----------
class Store:
    """R2 through the shared helper, or plain files in a folder (testing)"""
    def __init__(self, local):
        self.local = Path(local) if local else None
        if self.local:
            self.local.mkdir(parents=True, exist_ok=True)
        else:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            from r2 import R2
            self.r2, self.tmp = R2(), Path(os.environ.get("RUNNER_TEMP") or ".") / "changes"
            self.tmp.mkdir(parents=True, exist_ok=True)

    def read(self, key, default):
        try:
            if self.local:
                return json.loads((self.local / key.replace("/", "_")).read_text(encoding="utf-8"))
            p = self.tmp / key.replace("/", "_")
            self.r2.get(key, p)
            return json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            return default

    def write(self, key, obj):
        raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
        p = (self.local or self.tmp) / key.replace("/", "_")
        p.write_text(raw, encoding="utf-8")
        if not self.local:
            self.r2.put(p, key, "application/json")
        return len(raw)


def norm_key(s):
    import unicodedata
    t = unicodedata.normalize("NFKD", (s or "").lower().replace("&", " and "))
    t = re.sub(r"[\u0300-\u036f]", "", t)
    t = re.sub(r"[^\w]+|_", " ", t)
    for a, b in (("sulph", "sulf"), ("colour", "color"), ("flavour", "flavor"), ("aluminium", "aluminum"), ("iodised", "iodized"), ("fibre", "fiber")):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()


def dictionary_index(store):
    """names and codes of the live dictionary, to see whether a feed item names an ingredient we have. None when it cannot be read."""
    if store.local:
        return None
    import gzip
    try:
        man = store.read("manifest.json", None)
        p = store.tmp / "dictionary.json.gz"
        store.r2.get(man["dictionary"]["key"], p)
        doc = json.loads(gzip.decompress(p.read_bytes()))
    except Exception:
        return None
    names, codes = set(), set()
    for row in doc["ingredients"]:
        names.add(norm_key(row[1]))
        names.update(norm_key(x) for x in row[4])
        codes.update(str(c).lower() for c in row[3])
    return names, codes


def matched(item, idx):
    names, codes = idx
    return any(c[1:].lower() in codes for c in item.get("ins", [])) or any(norm_key(n) in names for n in item.get("names", []))


def main():
    local = sys.argv[sys.argv.index("--local") + 1] if "--local" in sys.argv else None
    store = Store(local)
    state = store.read(STATE, {})
    feed = store.read(FEED, {"items": []})
    overrides = store.read(OVERRIDES, {})
    first = not feed.get("items") or os.environ.get("CHANGES_BACKFILL") == "1"
    since = TODAY - datetime.timedelta(days=WINDOW_DAYS if first else 45)  # a later run only looks back 45 days; older items are already kept
    new, review, errors = [], [], {}
    for name, fn in (("US", us_items), ("EU", eu_items), ("IN", in_items)):
        try:
            got, rev = fn(since)
            new += got
            review += rev
            print("%s: %d items, %d for review" % (name, len(got), len(rev)))
        except Exception as e:
            errors[name] = str(e)[:120]
            print("%s: could not be read (%s); the earlier items stay" % (name, errors[name]))
    try:
        sig, rev = fssai_watch(state)
        state["fssai"] = {**state.get("fssai", {}), **sig}
        review += rev
        print("IN: compendium documents checked, %d changed" % len(rev))
    except Exception as e:
        print("IN: compendium documents could not be checked")
    if "US" in errors and "EU" in errors:
        raise SystemExit("both main sources failed; nothing published")

    by_id = {i["id"]: i for i in feed.get("items", [])}
    added = 0
    for i in new:
        if i["id"] not in by_id:
            added += 1
        by_id[i["id"]] = {**by_id.get(i["id"], {}), **i}
    items = []
    cutoff = (TODAY - datetime.timedelta(days=WINDOW_DAYS)).isoformat()
    for i in by_id.values():
        o = overrides.get(i["id"], {})
        if o.get("hide") or i["date"] < cutoff:
            continue
        for k in ("kind", "names", "ins", "title", "note", "confirmed"):
            if k in o:
                i[k] = o[k]
        i["label"] = LABEL[i["kind"]]
        items.append(i)
    items.sort(key=lambda i: (i["date"], i["id"]), reverse=True)
    out = {"version": 1, "generated": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "sources": {"US": "Federal Register (FDA final rules)", "EU": "EUR-Lex (acts amending Regulations 1333/2008, 1334/2008, 1223/2009)",
                       "IN": "FSSAI gazette notifications (only titles that clearly say ban, omission or limit are listed; the rest go to a review file)"},
           "stale": sorted(errors), "items": items}
    idx = dictionary_index(store)
    if idx:
        for i in items:
            if i["kind"] in ("banned", "permitted", "limit") and not matched(i, idx):
                review.append({"id": "nomatch-" + i["id"], "reason": "No ingredient in our data matches this item, so the app shows it as a plain note. Add an alias or an override",
                               "title": i["title"], "url": i["url"], "date": i["date"]})
    old_items = json.dumps(feed.get("items"), sort_keys=True)
    seen_review = {r["id"] for r in store.read(REVIEW, {"items": []})["items"]}
    rev_all = store.read(REVIEW, {"items": []})["items"] + [r for r in review if r["id"] not in seen_review]
    changed = old_items != json.dumps(items, sort_keys=True) or feed.get("stale") != out["stale"]
    if changed or first:
        n = store.write(FEED, out)
        store.write("private/changes/%s.json" % TODAY.isoformat(), out)
        print("feed written: %d items (%d new), %d bytes" % (len(items), added, n))
    else:
        print("feed unchanged: %d items" % len(items))
    store.write(REVIEW, {"updated": TODAY.isoformat(), "items": rev_all})
    store.write(STATE, state)
    print("review file: %d items" % len(rev_all))


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:
        print("failed:", type(e).__name__)
        sys.exit(1)
