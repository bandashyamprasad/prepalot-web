"""Makes Swara Shuddhi's chant audio with the Vagdhenu voice (Apache 2.0, github.com/prathoshap/vagdhenu), line by line, on a computer
with or without a graphics card. It can be stopped at any moment: every finished line is a file, and the next start carries on after the last one.

work.json: {"items":[{"t":"c/gayatri","of":"<hash of the words>","lines":[{"i":0,"p":["row", ...]}]}]}
out/<t with _>/<of>/<line>-<row>.flac   one clip for each row
out/<t with _>/<of>/done.json           written when all rows of a text are there

SV_PART=2/4 makes only the second quarter of the texts, so that several can run side by side on one large graphics card (gpu.sh does this).
"""
import fcntl, glob, json, os, sys, time, types
HERE = os.path.dirname(os.path.abspath(__file__)); BASE = os.environ.get('SV_BASE', os.path.expanduser('~/swara'))
R = BASE + '/vagdhenu/src'; sys.path[:0] = [HERE, BASE + '/indicf5', BASE + '/bigvgan', R]
PK, PN = map(int, os.environ.get('SV_PART', '1/1').split('/')); PART = f'-{PK}' if PN > 1 else ''
lock = open(BASE + f'/lock{PART}', 'w')
try: fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except OSError: sys.exit('already running')
import numpy as np, torch, soundfile as sf
sys.modules['f5_tts.model.trainer'] = types.ModuleType('t'); sys.modules['f5_tts.model.trainer'].Trainer = None
if not hasattr(torch.jit, 'script'): torch.jit.script = lambda f, *a, **k: f
import chant_text as C, prep_text as PT
from join import join
import f5_tts.infer.utils_infer as U
from f5_tts.model import DiT
import bigvgan
torch.set_num_threads(int(os.environ.get('SV_THREADS', os.cpu_count() or 4)))
DEV = 'cuda' if torch.cuda.is_available() else 'cpu'; HALF = torch.float16 if DEV == 'cuda' else torch.bfloat16
NFE = int(os.environ.get('SV_STEPS', 32)); B = R + '/reference_bank/'; M = BASE + '/models/'

def log(**k):
    k['at'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()); json.dump(k, open(BASE + f'/status{PART}.json', 'w'), ensure_ascii=False); print(k, flush=True)

bank = json.load(open(B + 'bank.json')); lut = {v['wav'][:-4]: v for v in bank.values() if isinstance(v, dict) and 'wav' in v}
primes = {k: v for k, v in bank['repeat_primes'].items() if isinstance(v, dict)}
cfm = U.load_model(DiT, dict(dim=1024, depth=22, heads=16, ff_mult=2, text_dim=512, conv_layers=4), mel_spec_type='vocos', vocab_file=B + 'vocab.txt', device=DEV)
ck = torch.load(M + 'voice_steer_ema_2026-06-17.pt', map_location='cpu', weights_only=True)['ema_model_state_dict']
cfm.load_state_dict({k.replace('ema_model.', ''): v for k, v in ck.items() if k not in ('initted', 'step')}, strict=False); del ck; cfm.eval()
g = bigvgan.BigVGAN(bigvgan.AttrDict(json.load(open(M + 'bigvgan.json'))))
b = torch.load(M + 'voc_bigvgan_EMA_2026-06-11.pth', map_location='cpu', weights_only=True); g.load_state_dict(b.get('model', b)); del b; g.remove_weight_norm(); g.eval().to(DEV)
class Voc:
    def decode(s, m):
        with torch.inference_mode(), torch.autocast(DEV, enabled=False): return g(m.float()).squeeze(1)
voc = Voc()

def knd(x):
    p = PT.model_text(x)
    for f in (C._anusvara_m, C._visarga_ksha, C._danda_fix, C._hna_metathesis, C._vocalic_l): p = f(p)
    return p
def ref(k, meter):
    e = lut.get(meter) or lut['anushtubh']; di = C._rep_depths(C._aksharas(k))[1]
    if di >= 3: e = primes.get('prime_jaya', e)            # जय जय जय and the like: this clip keeps the voice from losing count
    a, sr = sf.read(B + e['wav'], dtype='float32'); return (torch.from_numpy(a if a.ndim == 1 else a.mean(1))[None], sr), e['ref_text'], float(e.get('sec_per_syll') or .27)
def meters(w):                                             # each verse in its own tune; a line whose metre isn't known takes the most common one of the text
    k = [C.detect_meter_key('\n'.join(l['p'])) for l in w['lines']]; k = [x if x in lut else '' for x in k]; c = [x for x in k if x]
    common = max(set(c), key=c.count) if len(c) * 3 >= len(k) else 'anushtubh'
    return [x or common for x in k]
def say(x, meter, s0=60):
    k = knd(x); n = C.n_aksharas(k); a, t, sps = ref(k, meter); t = t if t.endswith(' ') else t.rstrip() + ' '
    for seed in (s0, s0 + 1, s0 + 2):
        torch.manual_seed(seed)
        with torch.autocast(DEV, HALF):
            w, _, _ = U.infer_batch_process(a, t, [k], cfm, voc, nfe_step=NFE, cfg_strength=3.0, fix_duration=a[0].shape[-1] / a[1] + n * max(sps, .27) + .15, device=DEV)
        w = np.asarray(w, np.float32)
        if np.sqrt((w ** 2).mean()) > .02: break
    # A soft s or sh at the start is quieter than the usual trimming level. Without fric=True most of it is cut off and Skandaya is heard as Kandaya.
    return C.gate(w / max(1, abs(w).max() / .97), fric=x.lstrip()[:1] in tuple('शषस'), halant=C._ends_halant(k))

only = set(sys.argv[1:]); W = json.load(open(BASE + '/work.json'))['items']; W = [w for w in W if not only or w['t'] in only][PK - 1::PN]
# redo.json: single rows that came out wrong, as [text, of, line, row, first seed]. Each is thrown away once and made again, and its text is put together again. To make a row again a second time, give it a new first seed.
# Texts that are no longer on the work list (words changed, or a doubt found) are left alone.
REDO = {}; NOW = {(w['t'], w['of']) for w in W}
for t, of, i, j, s0 in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'redo.json'))):
    D = f"{BASE}/out/{t.replace('/', '_')}/{of}"; f = f"{D}/{i:04d}-{j:02d}.flac"; REDO[f] = s0; K = f + '.redone' + ('' if s0 in (60, 70) else str(s0))
    if (t, of) in NOW and os.path.exists(f) and not os.path.exists(K):
        if os.path.exists(D + '/done.json'): os.remove(D + '/done.json')
        os.remove(f); open(K, 'w').close()
# Half-made texts from before the soft s was kept: their rows that start with s or sh are made again too, once.
S0 = BASE + '/soft_s_since'
if not os.path.exists(S0): open(S0, 'w').close()
for w in W:
    D = f"{BASE}/out/{w['t'].replace('/', '_')}/{w['of']}"
    if os.path.exists(D + '/done.json') or os.path.exists(f"{BASE}/ready/{w['t'].replace('/', '_')}.{w['of']}.json"): continue
    for l in w['lines']:
        for j, x in enumerate(l['p']):
            f = f"{D}/{l['i']:04d}-{j:02d}.flac"
            if x.lstrip()[:1] in tuple('शषस') and os.path.exists(f) and os.path.getmtime(f) < os.path.getmtime(S0): os.remove(f)
# Texts that only wait for a row to be made again come first, they are done in minutes.
W.sort(key=lambda w: not any(f.startswith(f"{BASE}/out/{w['t'].replace('/', '_')}/{w['of']}/") and not os.path.exists(f) for f in REDO))
rows = sum(len(l['p']) for w in W for l in w['lines']); made = 0; snd = 0.; T0 = time.time()
if os.environ.get('SV_MARK'): log(state='ready', rows=rows)
for w in W:
    D = f"{BASE}/out/{w['t'].replace('/', '_')}/{w['of']}"; os.makedirs(D, exist_ok=True)
    if os.path.exists(D + '/done.json'): continue
    for l, m in zip(w['lines'], meters(w)):
        for j, x in enumerate(l['p']):
            f = f"{D}/{l['i']:04d}-{j:02d}.flac"
            if os.path.exists(f): continue
            y = say(x, m, REDO.get(f, w.get('seed', 60))); sf.write(f + '.tmp', y, 24000, format='FLAC'); os.replace(f + '.tmp', f)
            made += 1; snd += len(y) / 24000; log(state='working', t=w['t'], line=l['i'], made=made, sound_s=round(snd, 1), machine_per_s=round((time.time() - T0) / snd, 1), have=len(glob.glob(BASE + '/out/*/*/*.flac')), of=rows)
    os.makedirs(BASE + '/ready', exist_ok=True); join(D, w, f"{BASE}/ready/{w['t'].replace('/', '_')}.{w['of']}")
    json.dump({'t': w['t'], 'of': w['of'], 'steps': NFE}, open(D + '/done.json', 'w')); log(state='text done', t=w['t'])
log(state='all done', made=made)
