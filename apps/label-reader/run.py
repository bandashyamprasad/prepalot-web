"""Monthly data update for the label reader app, run by .github/workflows/apps-label-reader.yml.

The merge and dictionary code is taken from the private app repository (LR_APP), so the published format is always the
one the app reads now. private snapshot (R2) -> refresh official sources -> PubChem -> merge + acceptance checks -> dictionary and lookup
shards -> drop check and privacy scan -> publish. Anything that fails stops the run before the live data is touched.
This repository is public: tool output goes to a log file that is stored in private R2; only counts are printed."""
import concurrent.futures, datetime, json, os, shutil, sqlite3, subprocess, sys, tarfile, time
from pathlib import Path

from r2 import R2

HERE = Path(__file__).resolve().parent
APP = Path(os.environ["LR_APP"]).resolve()  # checkout of the private app repository
WORK = Path(os.environ.get("LR_WORK") or "work").resolve()
BASE, ARCHIVE = WORK / "OCR DB", WORK / "ocr archive"  # the folder layout merge.py knows
OUT = BASE / "merged"
STAGING, CONFIG = BASE / "staging", BASE / "config"
LOG = WORK / "run.log"
SNAPSHOT, STATE = "private/baseline.tar.gz", "private/state.json"
APP_CAP = 1_000_000_000  # this app's share of R2
SNAPSHOT_CAP = 300_000_000
DROP = 0.95
DRY = os.environ.get("LR_DRY_RUN") == "1"
T0 = time.time()


def say(*a):
    msg = "[%5.0fs] %s" % (time.time() - T0, " ".join(str(x) for x in a))
    print(msg, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def tool(label, args, env=None):
    """run a step with its output in the private log only"""
    say(label)
    with open(LOG, "a", encoding="utf-8") as f:
        p = subprocess.run([sys.executable, *map(str, args)], stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, **(env or {})))
    if p.returncode:
        raise SystemExit("step failed: %s (exit %d); details in the private log" % (label, p.returncode))


def counts(shards):
    meta = json.loads((shards / "meta.json").read_text(encoding="utf-8"))
    d = json.loads((WORK / "dict" / "version.json").read_text(encoding="utf-8"))
    db = sqlite3.connect(OUT / "compounds.db")
    one = lambda s: db.execute(s).fetchone()[0]
    c = {"compounds": one("SELECT COUNT(*) FROM compounds"), "reachable": meta["compounds"], "names": meta["names"],
         "offline": d["ingredients"], "food_rules": one("SELECT COUNT(*) FROM rules WHERE segment='food' AND current=1 AND private=0")}
    for j, n in db.execute("SELECT jurisdiction, COUNT(DISTINCT compound_id) FROM rules WHERE segment='food' AND current=1 "
                           "AND private=0 AND jurisdiction IN ('IN','US','EU','CA','CODEX','JP') GROUP BY 1"):
        c["food_" + j] = n
    db.close()
    return meta, d, c


def main(store):
    say("R2 access through", store.how)
    store.get(SNAPSHOT, WORK / "baseline.tar.gz")
    with tarfile.open(WORK / "baseline.tar.gz") as t:
        t.extractall(WORK, filter="data")
    (WORK / "baseline.tar.gz").unlink()
    store.get(STATE, WORK / "state.json")
    state = json.loads((WORK / "state.json").read_text(encoding="utf-8"))

    if os.environ.get("LR_SKIP_REFRESH") != "1":
        tool("refresh official sources", [HERE / "refresh.py", STAGING])
        sources = {**state.get("sources", {}), **json.loads((BASE / "refresh_result.json").read_text(encoding="utf-8"))}
        for k, v in sources.items():
            say("  source", k, v)
    else:
        sources = state.get("sources", {})
    if not (STAGING / "pubchem" / "manifest.csv").exists():
        tool("download PubChem identity files", [HERE / "pubchem.py", STAGING])

    (OUT / "review").mkdir(parents=True, exist_ok=True)
    (OUT / "work").mkdir(exist_ok=True)
    tool("merge and acceptance checks", [APP / "pipeline" / "merge" / "merge.py"], {"LR_OCRDB": str(BASE)})
    say("acceptance checks passed")
    if os.environ.get("GITHUB_ACTIONS"):
        shutil.rmtree(STAGING / "pubchem", ignore_errors=True)
        shutil.rmtree(OUT / "work", ignore_errors=True)

    shards = APP / "pipeline" / "work" / "lookup"
    tool("build dictionary and lookup shards", [APP / "scripts" / "make_dictionary.py", OUT / "compounds.db"],
         {"LR_DICT_OUT": str(WORK / "dict")})
    meta, dmeta, now = counts(shards)
    say("counts", json.dumps(now))
    low = {k: (v, now.get(k, 0)) for k, v in state.get("counts", {}).items() if now.get(k, 0) < DROP * v}
    if low:
        raise SystemExit("NOT PUBLISHED: counts dropped (previous, now): %s" % json.dumps(low))
    # publish guard: entries that disappear, or region grades that no counterpart carries any more, hold the publish when they pass the limits.
    # The diff report is always stored in private R2 (private/diff/<time>.txt) so every change can be checked afterwards.
    probe = WORK / "probe.json"
    store.get("manifest.json", probe)
    lk = json.loads(probe.read_text(encoding="utf-8"))["dictionary"]["key"]
    store.get(lk, WORK / "live_dict.json.gz")
    say("publish guard: compare with the live dictionary")
    max_removed, max_lost = os.environ.get("LR_MAX_REMOVED", "90"), os.environ.get("LR_MAX_LOST", "225")
    with open(LOG, "a", encoding="utf-8") as f:
        rc = subprocess.run([sys.executable, HERE / "compare_dict.py", WORK / "live_dict.json.gz", WORK / "dict" / "dictionary.json.gz",
                             WORK / "compare_details.txt", max_removed, max_lost], stdout=f, stderr=subprocess.STDOUT).returncode
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M")
    if (WORK / "compare_details.txt").exists():
        store.put(WORK / "compare_details.txt", "private/diff/%s.txt" % stamp, "text/plain")
    if rc:
        store.put(LOG, "private/last_run.log", "text/plain")
        txt = (WORK / "compare_details.txt").read_text(encoding="utf-8")  # entry names in the public dictionary are public data
        print("\n".join(x[:240] for x in txt.splitlines()[:40]))
        raise SystemExit("NOT PUBLISHED: more entries disappeared or lost a grade than allowed (%s removed, %s lost); report: private/diff/%s.txt" % (max_removed, max_lost, stamp))
    tool("privacy scan", [HERE / "scan.py", OUT / "compounds.db", CONFIG / "private.json", shards, WORK / "dict"])

    # new private snapshot: the same layout, with the refreshed extracts
    snap = WORK / "baseline.tar.gz"
    with tarfile.open(snap, "w:gz") as t:
        for top in ("OCR DB/staging", "OCR DB/clean_db", "OCR DB/config", "ocr archive"):
            t.add(WORK / top, arcname=top, filter=lambda i: None if "/pubchem" in i.name or "__pycache__" in i.name
                  or i.name.endswith((".py", "staging/keep")) else i)
    if snap.stat().st_size > SNAPSHOT_CAP:
        raise SystemExit("NOT PUBLISHED: private snapshot too large: %d bytes" % snap.stat().st_size)

    live_file = WORK / "live.json"
    store.get("manifest.json", live_file)
    live = json.loads(live_file.read_text(encoding="utf-8"))
    built = datetime.datetime.now(datetime.timezone.utc)
    prefix = "packs/%s/" % built.strftime("%Y%m%d%H%M")
    dfile = WORK / "dict" / "dictionary.json.gz"
    dictionary = dict(dmeta, key=prefix + "dictionary.json.gz", gzSize=dfile.stat().st_size)
    old = []
    if live.get("lookup"):
        old += ["%ss%03d.json.gz" % (live["lookup"]["key"], n) for n in range(live["lookup"]["shards"])]
    if live.get("dictionary"):
        old.append(live["dictionary"]["key"])
    manifest = {"version": built.strftime("%Y.%m.%d"), "built_at": built.isoformat(timespec="seconds"), "files": live.get("files", []),
                "lookup": dict(meta, key=prefix), "dictionary": dictionary, "attribution": live.get("attribution", "")}
    total = sum(f["size"] for f in manifest["files"]) + meta["size"] + dfile.stat().st_size + snap.stat().st_size
    say("R2 for this app after publishing: %.0f MB (private snapshot %.0f MB)" % (total / 1e6, snap.stat().st_size / 1e6))
    if total > APP_CAP:
        raise SystemExit("NOT PUBLISHED: over the R2 cap")
    if DRY:
        say("dry run: nothing uploaded")
        return

    files = [(f, prefix + f.name) for f in sorted(shards.glob("s*.json.gz"))] + [(dfile, dictionary["key"])]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda x: store.put(x[0], x[1], "application/gzip"), files))
    mf = WORK / "manifest.json"
    mf.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    store.put(mf, "manifest.json", "application/json")
    say("published", len(files), "files, version", dictionary["version"])
    if os.environ.get("LR_KEEP_PREVIOUS") == "1":
        # rollback copy: the previous manifest is kept next to the live one and the old data files are not deleted this time
        store.put(live_file, "rollback/manifest.%s.json" % built.strftime("%Y%m%d%H%M"), "application/json")
        say("kept the previous manifest and", len(old), "old objects for rollback")
    else:
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            list(pool.map(store.delete, old))
        say("deleted", len(old), "old objects")
    (WORK / "state.json").write_text(json.dumps({"counts": now, "sources": sources, "published": dictionary["version"]}), encoding="utf-8")
    store.put(snap, SNAPSHOT, "application/gzip")
    store.put(WORK / "state.json", STATE, "application/json")
    used = store.usage()
    if used:
        say("bucket now: %d objects, %.0f MB" % (used[0], used[1] / 1e6))


if __name__ == "__main__":
    WORK.mkdir(parents=True, exist_ok=True)
    store = R2()
    try:
        main(store)
    except SystemExit as e:
        say(e)
        raise
    except BaseException as e:
        import traceback
        with open(LOG, "a", encoding="utf-8") as f:
            traceback.print_exc(file=f)
        say("failed:", type(e).__name__, "(details in the private log)")
        sys.exit(1)
    finally:
        if not DRY:
            try:
                store.put(LOG, "private/last_run.log", "text/plain")
            except Exception:
                print("could not store the private log")
