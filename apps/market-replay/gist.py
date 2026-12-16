"""Daily market gist from the stored raw 5-minute data: last completed session vs the one before.
Usage: python gist.py <raw_dir> <out_json>. Output: indices, sector funds, breadth, biggest risers/fallers (liquid, price >= 5).
Pure arithmetic on stored data. No predictions, no recommendations, never live."""
import sys, os, json
import pandas as pd
raw, out = sys.argv[1], sys.argv[2]
IDX = ["SPY", "QQQ", "DIA", "IWM"]; SEC = ["XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLU", "XLB", "XLRE", "XLC"]
rows = []
for f in sorted(os.listdir(raw)):
    if not f.endswith(".parquet"): continue
    try:
        d = pd.read_parquet(os.path.join(raw, f)); d.columns = [c.lower() for c in d.columns]
        d["day"] = pd.to_datetime(d["datetime"]).dt.date
        g = d.groupby("day").agg(c=("close", "last"), v=("volume", "sum")).tail(2)
        if len(g) < 2: continue
        rows.append((f[:-8], g.index[-1], float(g.c.iloc[-1]), float(g.c.iloc[-2]), float(g.v.iloc[-1])))
    except Exception: continue
if not rows: sys.exit("no data")
last = max(r[1] for r in rows)
rows = [r for r in rows if r[1] == last]  # only symbols that traded on the newest session
R = {s: dict(s=s, c=c, p=100 * (c / p0 - 1), v=v) for s, _, c, p0, v in rows if p0 > 0}
liquid = [x for x in R.values() if x["c"] >= 5 and x["c"] * x["v"] >= 50000]
liquid.sort(key=lambda x: x["p"])
rnd = lambda x: dict(s=x["s"], c=round(x["c"], 2), p=round(x["p"], 2))
j = dict(date=str(last), n=len(R), adv=sum(1 for x in R.values() if x["p"] > 0.005), dec=sum(1 for x in R.values() if x["p"] < -0.005))
j["flat"] = j["n"] - j["adv"] - j["dec"]
j["idx"] = [rnd(R[s]) for s in IDX if s in R]; j["sec"] = [rnd(R[s]) for s in SEC if s in R]
j["up"] = [rnd(x) for x in liquid[::-1][:10]]; j["dn"] = [rnd(x) for x in liquid[:10]]
json.dump(j, open(out, "w")); print("gist for", last, "symbols", j["n"])
