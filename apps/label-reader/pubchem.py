"""Fetch the three PubChem identity files into STAGING/pubchem and write the manifest merge.py expects.
  python pubchem.py STAGING_DIR"""
import hashlib, subprocess, sys, time, urllib.request
from pathlib import Path

BASE = "https://ftp.ncbi.nlm.nih.gov/pubchem/Compound/Extras/"
FILES = ("CID-Synonym-filtered.gz", "CID-InChI-Key.gz", "CID-Parent.gz")
out = Path(sys.argv[1]) / "pubchem"
out.mkdir(parents=True, exist_ok=True)
lines = ["file,bytes,md5,url,source_date"]
for name in FILES:
    path = out / name
    for attempt in range(3):
        t = time.time()
        subprocess.run(["curl", "-sS", "--fail", "--retry", "5", "--retry-delay", "20", "-C", "-", "-o", str(path), BASE + name])
        with urllib.request.urlopen(BASE + name + ".md5", timeout=120) as r:
            want = r.read().split()[0].decode()
        h = hashlib.md5()
        if path.exists():
            with open(path, "rb") as f:
                for chunk in iter(lambda: f.read(1 << 22), b""):
                    h.update(chunk)
        if h.hexdigest() == want:
            break
        path.unlink(missing_ok=True)  # changed upstream or damaged: start again
    else:
        sys.exit("PubChem download failed: " + name)
    print(name, path.stat().st_size, "bytes in", int(time.time() - t), "s", flush=True)
    lines.append(f"{name},{path.stat().st_size},ok,{BASE + name},{time.strftime('%Y-%m-%d')}")
(out / "manifest.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
