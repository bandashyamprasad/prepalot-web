"""Download 5-min IEX bars (parquet) from HF Data Library.
Usage: python scripts/download_iex.py scripts/symbols.txt     (a .txt list)
       python scripts/download_iex.py --all                   (every ticker HF lists, ~1,250)
       python scripts/download_iex.py AAPL MSFT               (explicit symbols)
Key: HF_API_KEY in .env (git-ignored) or env. Rate limit is 100 downloads/minute: we stay near 85.
Resumable via raw/checkpoint.json; --fresh ignores the checkpoint (use for the daily refresh). Exit code 3 = key rejected (expired)."""
import os, sys, time, json, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
args = [a for a in sys.argv[1:] if not a.startswith("--")]
OUT, CHECK, ERR = "raw", "raw/checkpoint.json", "raw/errors.log"
BASE = "https://api.hfdatalibrary.com/v1"
UA = {"User-Agent": "Mozilla/5.0"}  # Cloudflare blocks Python's default agent (error 1010)
os.makedirs(OUT, exist_ok=True)
def key():
    if os.environ.get("HF_API_KEY"): return os.environ["HF_API_KEY"].strip()
    for l in open(".env", encoding="utf-8"):
        if l.startswith("HF_API_KEY="): return l.split("=", 1)[1].strip()
    sys.exit("Missing HF_API_KEY")
def logerr(m):
    with open(ERR, "a", encoding="utf-8") as f: f.write(m + "\n")
lock, last = threading.Lock(), [0.0]
def pace():  # global limiter: one download request every 0.7 s (~85/min)
    with lock:
        w = last[0] + 0.7 - time.time()
        if w > 0: time.sleep(w)
        last[0] = time.time()
AUTH_FAIL = False
def get(url, hdr, tries=4):
    global AUTH_FAIL
    for n in range(tries):
        try:
            pace()
            return urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **hdr}), timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and "download-token" in url: AUTH_FAIL = True; return None
            if e.code == 404: logerr(f"{url}: 404"); return None
            logerr(f"{url} try{n}: {e}"); time.sleep(int(e.headers.get("Retry-After", 2 ** n)) if e.code == 429 else 2 ** n)
        except Exception as e:
            logerr(f"{url} try{n}: {e}"); time.sleep(2 ** n)
    return None
if "--all" in sys.argv:
    SYMBOLS = [x["ticker"] for x in json.loads(get(BASE + "/symbols", {}))["symbols"]]
elif len(args) == 1 and args[0].endswith(".txt"):
    SYMBOLS = [l.strip().upper() for l in open(args[0], encoding="utf-8") if l.strip() and not l.startswith("#")]
else:
    SYMBOLS = [a.upper() for a in args] or ["AAPL"]
done = set(json.load(open(CHECK))) if os.path.exists(CHECK) and "--fresh" not in sys.argv else set()
K = key(); todo = [s for s in SYMBOLS if s not in done]; count = [0]
def one(s):
    if AUTH_FAIL: return
    r = get(f"{BASE}/download-token/{s}?version=clean&timeframe=5min&format=parquet", {"X-API-Key": K})
    j = json.loads(r) if r else {}
    link = j.get("url") or j.get("download_url")
    d = get(link, {}) if link else None
    if d:
        open(f"{OUT}/{s}.parquet", "wb").write(d)
        with lock:
            done.add(s); count[0] += 1
            if count[0] % 25 == 0: json.dump(sorted(done), open(CHECK, "w")); print(f"{count[0]}/{len(todo)}", flush=True)
with ThreadPoolExecutor(4) as ex: list(ex.map(one, todo))
json.dump(sorted(done), open(CHECK, "w"))
print(f"downloaded {count[0]} of {len(todo)}")
if AUTH_FAIL: print("HF API key rejected (expired?)"); sys.exit(3)
