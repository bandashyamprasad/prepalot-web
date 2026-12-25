"""Puts the clips of one text together: one MP3, and the start and end of every line, taken from the clips themselves so the words on the screen keep time."""
import json, os, sys, numpy as np, soundfile as sf
SR = 24000; ROW, LINE, HEAD, TAIL = .45, .85, .30, .60          # seconds of quiet between rows, between lines, before and after
def level(x):
    n = SR * 4 // 10; p = np.array([(x[i:i + n] ** 2).mean() for i in range(0, max(1, len(x) - n), n // 4)]); p = p[p > max(1e-6, p.max() * .01)]
    return np.sqrt(p.mean())
def join(D, w, out):
    parts, t, pos = [np.zeros(int(HEAD * SR), np.float32)], [], int(HEAD * SR)
    for k, l in enumerate(w['lines']):
        a = pos
        for j in range(len(l['p'])):
            y, sr = sf.read(f"{D}/{l['i']:04d}-{j:02d}.flac", dtype='float32'); assert sr == SR
            y = y * (.11 / level(y)); parts.append(y); pos += len(y); b = pos
            q = int((ROW if j < len(l['p']) - 1 else LINE if k < len(w['lines']) - 1 else TAIL) * SR); parts.append(np.zeros(q, np.float32)); pos += q
        t.append([l['i'], round(a / SR, 2), round(b / SR, 2)])
    x = np.concatenate(parts); x = np.where(abs(x) > .7, np.sign(x) * (.7 + .25 * np.tanh((abs(x) - .7) / .25)), x)   # only the loudest peaks are bent
    sf.write(out + '.mp3', x, SR, format='MP3', subtype='MPEG_LAYER_III', bitrate_mode='CONSTANT', compression_level=.8)
    json.dump({'t': w['t'], 'of': w['of'], 'by': 'vagdhenu', 'seconds': round(len(x) / SR, 2), 'lines': t}, open(out + '.json', 'w'))
if __name__ == '__main__':
    B = os.environ['SV_BASE']; os.makedirs(B + '/ready', exist_ok=True)
    for w in json.load(open(B + '/work.json'))['items']:
        n = w['t'].replace('/', '_'); D = f"{B}/out/{n}/{w['of']}"
        if os.path.exists(D + '/done.json'): join(D, w, f"{B}/ready/{n}.{w['of']}"); print(n)
