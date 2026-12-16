"""Upload built market data to R2 bucket market-replay-data (S3 API). Touches ONLY that bucket.
Usage: python upload_r2.py <built_dir> [--recent N]   (--recent N: index.json + newest N year files per symbol)
Env: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY. Objects are stored under iex/."""
import os, sys, boto3
from concurrent.futures import ThreadPoolExecutor
BUCKET = "market-replay-data"
MAX_FULL_BYTES = 900 * 1024 * 1024  # bucket cap is 1 GB
PREFIX = sys.argv[sys.argv.index("--prefix") + 1] if "--prefix" in sys.argv else "iex"
root = sys.argv[1]
recent = int(sys.argv[sys.argv.index("--recent") + 1]) if "--recent" in sys.argv else 0
files = [os.path.join(d, f) for d, _, fs in os.walk(root) for f in fs]
if recent:
    by, keep = {}, []
    for p in files:
        (by.setdefault(os.path.dirname(p), []) if p.endswith(".dat") else keep).append(p)
    for l in by.values(): keep += sorted(l)[-recent:]
    files = keep
total = sum(os.path.getsize(p) for p in files)
print(f"{len(files)} files, {total/1e6:.1f} MB to upload")
if not recent and total > MAX_FULL_BYTES: sys.exit("ERROR: full set exceeds 900 MB, reduce history (MR_FROM_YEAR) before uploading")
s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com", region_name="auto",
                  aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"])
def put(p):
    key = PREFIX + "/" + os.path.relpath(p, root).replace("\\", "/")
    for n in range(4):
        try:
            s3.put_object(Bucket=BUCKET, Key=key, Body=open(p, "rb").read(),
                          ContentType="application/json" if p.endswith(".json") else "application/octet-stream"); return True
        except Exception as e: err = e
    print("FAILED", key, err); return False
# index.json last so readers never see an index pointing to missing files
data = [p for p in files if not p.endswith("index.json")]
with ThreadPoolExecutor(12) as ex: ok = sum(ex.map(put, data))
ok += sum(put(p) for p in files if p.endswith("index.json"))
print(f"uploaded {ok}/{len(files)}"); sys.exit(0 if ok == len(files) else 1)

# prune: remove stored symbols that are no longer in the index (delisted / inactive). Only under iex/, only on a full upload.
if not recent and PREFIX == "iex":
    import json
    keep = {x["symbol"] for x in json.load(open(os.path.join(root, "index.json")))["symbols"]}
    gone, tok = [], None
    while True:
        r = s3.list_objects_v2(Bucket=BUCKET, Prefix="iex/", **({"ContinuationToken": tok} if tok else {}))
        gone += [o["Key"] for o in r.get("Contents", []) if o["Key"].count("/") == 2 and o["Key"].split("/")[1] not in keep]
        tok = r.get("NextContinuationToken")
        if not tok: break
    for i in range(0, len(gone), 1000):
        s3.delete_objects(Bucket=BUCKET, Delete={"Objects": [{"Key": k} for k in gone[i:i + 1000]]})
    print(f"pruned {len(gone)} stored files of inactive symbols")
