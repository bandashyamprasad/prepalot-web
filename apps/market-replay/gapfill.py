"""Fill the gap between the HF data end and the last COMPLETED US session with Yahoo 5-minute bars (last ~60 days).
Usage: python gapfill.py [raw_dir=raw]. Edits raw/<SYM>.parquet in place (naive US/Eastern 'datetime', like HF data).
Never adds the current unfinished session. Best effort: any failure for a symbol is skipped, exit code is always 0."""
import sys, os, json, time, urllib.request, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
raw = sys.argv[1] if len(sys.argv) > 1 else "raw"
NY = "America/New_York"
UA = {"User-Agent": "Mozilla/5.0"}
def chart(sym):
    y = sym.replace(".", "-")
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(y)}?range=60d&interval=5m&includePrePost=false"
    for n in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))["chart"]["result"][0]
        except Exception as e:
            if "404" in str(e): return "dead"
            time.sleep(2 * (n + 1) * (2 if "429" in str(e) else 1))
    return "error"
def frame(res):
    q = res["indicators"]["quote"][0]
    df = pd.DataFrame({"t": res.get("timestamp") or [], "open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"], "volume": q["volume"]}).dropna(subset=["open", "high", "low", "close"])
    ts = pd.to_datetime(df.t, unit="s", utc=True).dt.tz_convert(NY)
    now = pd.Timestamp.now(tz=NY)
    done = (ts.dt.normalize() < now.normalize()) | ((ts.dt.normalize() == now.normalize()) & (now.hour >= 17))  # completed sessions only
    df = df[done.values].assign(datetime=ts[done.values].dt.tz_localize(None))
    return df[["datetime", "open", "high", "low", "close", "volume"]]
files = sorted(f for f in os.listdir(raw) if f.endswith(".parquet"))
def last_of(f):
    d = pd.read_parquet(os.path.join(raw, f), columns=None); d.columns = [c.lower() for c in d.columns]
    return pd.to_datetime(d["datetime"]).max()
# reference: newest completed session according to SPY (or the first symbol)
_r = chart("SPY")
ref = frame(_r if isinstance(_r, dict) else {"timestamp": [], "indicators": {"quote": [{"open": [], "high": [], "low": [], "close": [], "volume": []}]}})
if ref.empty: print("no Yahoo reference, skipping gap fill"); sys.exit(0)
target = ref.datetime.max().normalize()
print("newest completed session:", target.date())
# ---- ticker renames: if HF stopped recently under the old ticker and Yahoo has the new one, continue the history under the new ticker.
# (A rename is only applied when Yahoo says the old ticker is dead AND the new one trades; renames that ended long ago are not joined, to avoid a hole in the history.)
RENAMES = {"BK": "BNY", "FB": "META", "ABC": "COR", "ANTM": "ELV", "FLT": "CPAY", "ADS": "BFH", "PKI": "RVTY", "FBHS": "FBIN", "BLL": "BALL", "CDAY": "DAY", "HFC": "DINO", "FISV": "FI", "RE": "EG", "GPS": "GAP", "PEAK": "DOC", "MMC": "MRSH"}
ALIASES = {}
try:
    _s = pd.read_parquet(os.path.join(raw, "SPY.parquet")); _s.columns = [c.lower() for c in _s.columns]; HFNEW = pd.to_datetime(_s["datetime"]).max()
except Exception: HFNEW = target - pd.Timedelta(days=30)
for old, new in RENAMES.items():
    po, pn = os.path.join(raw, old + ".parquet"), os.path.join(raw, new + ".parquet")
    try:
        if not os.path.exists(po) or os.path.exists(pn): continue
        d = pd.read_parquet(po); d.columns = [c.lower() for c in d.columns]
        if pd.to_datetime(d["datetime"]).max() < HFNEW - pd.Timedelta(days=15): continue
        ro, rn = chart(old), chart(new)
        if (ro == "dead" or (isinstance(ro, dict) and not (ro.get("timestamp") or []))) and isinstance(rn, dict) and (rn.get("timestamp") or []):
            d.to_parquet(pn, index=False); os.remove(po); ALIASES[old] = new; print("renamed", old, "->", new)
    except Exception as e: print("rename skipped", old, str(e)[:60])
json.dump(ALIASES, open(os.path.join(raw, "aliases.json"), "w"))
files = sorted(f for f in os.listdir(raw) if f.endswith(".parquet"))
STATUS = {}
def work(f):
    try:
        p = os.path.join(raw, f); d = pd.read_parquet(p); d.columns = [c.lower() for c in d.columns]
        last = pd.to_datetime(d["datetime"]).max()
        if last.normalize() >= target: return 0
        res = chart(f[:-8]); time.sleep(0.25)
        if res == "error": STATUS[f[:-8]] = "error"; return -1
        if res == "dead" or not res or not (res.get("timestamp") or []):
            STATUS[f[:-8]] = "dead"
            if last >= HFNEW - pd.Timedelta(days=15): print("RENAME-OR-DELISTED candidate (HF ended recently, Yahoo has nothing):", f[:-8])
            return 0
        n = frame(res)
        STATUS[f[:-8]] = "ok" if (not n.empty and n.datetime.max().normalize() >= target - pd.Timedelta(days=10)) else "dead"
        n = n[n.datetime > last]
        if n.empty: return 0
        d["datetime"] = pd.to_datetime(d["datetime"])
        pd.concat([d, n], ignore_index=True).to_parquet(p, index=False); return len(n)
    except Exception as e:
        print("skip", f, str(e)[:80]); return 0
with ThreadPoolExecutor(3) as ex: r = list(ex.map(work, files))
for rnd in range(4):  # slower retry passes for symbols Yahoo failed to answer (rate limits); real delistings stay missing
    miss = [f for f, x in zip(files, r) if x == -1]
    if not miss: break
    print(f"retry pass {rnd + 1}: {len(miss)} symbols"); time.sleep(30)
    for f in miss:
        time.sleep(2.0); r[files.index(f)] = work(f)
print(f"filled {sum(1 for x in r if x>0)} symbols, {sum(x for x in r if x>0)} bars")

# status per symbol so the build only drops symbols Yahoo confirms are not trading (never because of a failed request)
json.dump(STATUS, open(os.path.join(raw, "yahoo_status.json"), "w"))
print("status:", {k: sum(1 for v in STATUS.values() if v == k) for k in set(STATUS.values())})
