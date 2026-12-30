"""Puts back single row clips that were thrown away by mistake, cut from the finished MP3 of the same text. Only fills gaps, never touches a clip that is there.
Rows named in redo.json stay away, because those have to be made again."""
import json, os, re, sys, numpy as np, soundfile as sf
BASE = os.environ.get('SV_BASE', os.path.expanduser('~/swara')); H = os.path.dirname(os.path.abspath(__file__))
REDO = {(t, i, j) for t, _, i, j, _ in json.load(open(H + '/redo.json'))}; n = bad = 0
for w in json.load(open(BASE + '/work.json'))['items']:
    q = w['t'].replace('/', '_'); D = f"{BASE}/out/{q}/{w['of']}"; R = f"{BASE}/ready/{q}.{w['of']}"
    rows = [(l['i'], j) for l in w['lines'] for j in range(len(l['p']))]
    gap = [r for r in rows if (w['t'], *r) not in REDO and not os.path.exists(f"{D}/{r[0]:04d}-{r[1]:02d}.flac")]
    if not gap or not os.path.exists(R + '.json') or os.path.exists(D + '/done.json'): continue
    x, sr = sf.read(R + '.mp3', dtype='float32'); assert sr == 24000
    e = np.sqrt(np.convolve(x ** 2, np.ones(240) / 240, 'same')[::240] + 1e-12); quiet = 20 * np.log10(e) < -58
    seg, p, k = [], 0, 0                                      # rows are kept apart by at least .45 s of quiet
    while k < len(quiet):
        j = k
        while j < len(quiet) and quiet[j] == quiet[k]: j += 1
        if quiet[k] and j - k >= 33:
            if k > p + 3: seg.append((p, k))
            p = j
        k = j
    if len(quiet) - p > 8: seg.append((p, len(quiet)))
    if len(seg) != len(rows): print('left alone', w['t'], len(seg), len(rows)); bad += 1; continue
    for r, (a, b) in zip(rows, seg):
        if r in gap: sf.write(f"{D}/{r[0]:04d}-{r[1]:02d}.flac", x[max(0, a * 240 - 720):b * 240 + 720], 24000, format='FLAC'); n += 1
print('put back', n, 'rows; texts left alone', bad)
