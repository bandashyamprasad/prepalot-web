"""Convert raw/<SYM>.parquet (IEX 5-min bars, naive US/Eastern) into compact per-year files for the website.
Usage: python scripts/build_data.py [raw_dir] [out_dir]     defaults: raw  public/data/iex
Output: <out>/<SYM>/<year>.dat  = gzip( little-endian int32 columns: n, then t(delta), o,h,l,c (delta, price*10000), v )
        <out>/index.json        = symbols, first/last timestamps (UTC seconds), years, build time
Validation (dropped rows are counted in build.log): duplicate times, bad OHLC, non-positive prices."""
import sys, os, json, gzip, struct, time
import pandas as pd, numpy as np
raw = sys.argv[1] if len(sys.argv) > 1 else "raw"
out = sys.argv[2] if len(sys.argv) > 2 else "public/data/iex"
os.makedirs(out, exist_ok=True)
FROM_YEAR = int(os.environ.get("MR_FROM_YEAR", "0"))  # skip older years to save storage
log = open(os.path.join(os.path.dirname(out.rstrip('/\\')) or ".", "build.log"), "a", encoding="utf-8")
index = []
def enc(a):
    a = np.asarray(a, dtype=np.int64); d = np.diff(a, prepend=0)  # first value absolute, rest deltas
    return d.astype("<i4").tobytes()
for f in sorted(os.listdir(raw)):
    if not f.endswith(".parquet"): continue
    sym = f[:-8]; df = pd.read_parquet(os.path.join(raw, f))
    n0 = len(df)
    df = df.rename(columns={c: c.lower() for c in df.columns})
    ts = pd.to_datetime(df["datetime"]).dt.tz_localize("America/New_York", ambiguous="NaT", nonexistent="NaT")
    df = df.assign(t=(ts.dt.tz_convert("UTC") - pd.Timestamp("1970-01-01", tz="UTC")) // pd.Timedelta(seconds=1)).dropna(subset=["open", "high", "low", "close"])
    df = df[ts.notna().reindex(df.index, fill_value=False)]
    df = df.sort_values("t").drop_duplicates("t")
    bad = ~((df.high >= df[["open", "close", "low"]].max(axis=1) - 1e-9) & (df.low <= df[["open", "close", "high"]].min(axis=1) + 1e-9) & (df.low > 0))
    df = df[~bad]
    log.write(f"{time.strftime('%F %T')} {sym}: {n0} rows in, {len(df)} kept, {int(bad.sum())} bad OHLC\n")
    if df.empty: continue
    df["y"] = pd.to_datetime(df.t.astype("int64"), unit="s").dt.year
    os.makedirs(os.path.join(out, sym), exist_ok=True)
    for y, g in df.groupby("y"):
        if y < FROM_YEAR: continue
        body = struct.pack("<i", len(g)) + enc(g.t) + b"".join(enc((g[c] * 10000).round()) for c in ("open", "high", "low", "close")) + g.volume.fillna(0).to_numpy().astype("<i4").tobytes()
        open(os.path.join(out, sym, f"{y}.dat"), "wb").write(gzip.compress(body, 9))
    index.append({"symbol": sym, "first": int(df.t.min()), "last": int(df.t.max()), "years": sorted(int(y) for y in df.y.unique() if y >= FROM_YEAR)})
# drop symbols that are no longer actively traded (last bar more than STALE_DAYS before the newest bar overall)
STALE = int(os.environ.get("MR_STALE_DAYS", "10")) * 86400
newest = max((x["last"] for x in index), default=0)
try: ystat = json.load(open(os.path.join(raw, "yahoo_status.json")))
except Exception: ystat = {}
# drop symbols whose newest bar is more than STALE days before the newest bar of all symbols (delisted / inactive). No Yahoo involved.
dead = [x["symbol"] for x in index if x["last"] < newest - STALE and ystat.get(x["symbol"], "dead") == "dead"]
if dead:
    import shutil
    for d in dead: shutil.rmtree(os.path.join(out, d), ignore_errors=True)
    index = [x for x in index if x["symbol"] not in dead]
    print("dropped", len(dead), "inactive symbols")
try: aliases = json.load(open(os.path.join(raw, "aliases.json")))
except Exception: aliases = {}
json.dump({"built": int(time.time()), "aliases": aliases, "tf": "5m", "source": "IEX via HF Data Library (CC BY 4.0)", "symbols": index}, open(os.path.join(out, "index.json"), "w"))
print(len(index), "symbols written to", out)
