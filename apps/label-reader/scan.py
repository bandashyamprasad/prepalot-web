"""Refuse to publish private content.  python scan.py compounds.db private.json FILE_OR_FOLDER...
Looks (inside .gz too) for names that exist only in private=1 rows, and for the patterns and words listed in the
private configuration (never written into this repository)."""
import gzip, json, re, sqlite3, sys
from pathlib import Path


def words_of(s):
    s = s.lower().replace("sulph", "sulf").replace("colour", "color").replace("&", " and ")
    return " ".join(re.findall(r"[^\W_]+", s))


def norm(s):
    return words_of(re.sub(r"\s*(?:\[[^\]]*\]|\((?:[A-Z]{2,4}|[A-Z]{2}/[A-Z]{2})\))\s*$", "", s))


def strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        for v in x:
            yield from strings(v)
    elif isinstance(x, dict):
        for k, v in x.items():
            yield k
            yield from strings(v)


def main(db_path, config, targets):
    cfg = json.loads(Path(config).read_text(encoding="utf-8"))
    patterns = {k: re.compile(v, re.I) for k, v in cfg["patterns"].items()}
    words = [w.lower() for w in cfg["words"]]
    db = sqlite3.connect(db_path)
    public = {f(n) for (n,) in db.execute("SELECT name FROM names WHERE private=0") for f in (norm, words_of)}
    private = {norm(n) for (n,) in db.execute("SELECT name FROM names WHERE private=1")} - public
    if not private:
        sys.exit("SCAN FAIL: no private names in the database, the check would be empty")
    files, bad = [], []
    for t in targets:
        p = Path(t)
        files += [f for f in p.rglob("*") if f.is_file()] if p.is_dir() else [p]
    for f in files:
        data = f.read_bytes()
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        text = data.decode("utf-8", errors="ignore")
        for label, rx in patterns.items():
            if rx.search(text):
                bad.append((f.name, label))
        low = text.lower()
        bad += [(f.name, "personal word") for w in words if re.search(r"\b%s\b" % re.escape(w), low)]
        if ".json" in f.name and {norm(s) for s in strings(json.loads(text))} & private:
            bad.append((f.name, "private-only name"))
    for b in bad[:30]:
        print("SCAN FAIL", *b)
    print("scanned %d files against %d private-only names: %s" % (len(files), len(private), "%d problems" % len(bad) if bad else "clean"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3:]))
