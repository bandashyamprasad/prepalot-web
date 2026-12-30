# Opens one installed app, taps through its main screens and prints what was reached.
# Nothing is created, sent or posted: only tabs, menus and reading screens are tapped.
import re, subprocess, sys, time, xml.etree.ElementTree as ET

PKG, APK = {
    'cruixo': 'in.cruixo.app', 'morcket': 'in.morcket.app', 'swara': 'in.swarashuddhi.app',
    'ingresense': 'in.ingresense.app', 'prepalot': 'in.prepalot.app', 'none': ''}[sys.argv[1]], sys.argv[2] if len(sys.argv) > 2 else ''
FIRST = ['^english', '^skip', '^got it', '^continue$', '^not now', '^ok$', '^i agree', '^agree$', '^close$', '^later', '^done$', '^start$']
TOUR = {
    'cruixo': ['guides', 'emergency', 'find a place|places', '^more', 'plan', 'map', 'settings'],
    'morcket': ['^money', '^chart', 'yahoo|us stocks|india', '^load|^start|play', '^learn', '^today', '^more|^info'],
    'swara': ['songs', 'ganesh', 'listen|play', 'puja', 'guide', 'settings|more', 'voice'],
    'ingresense': ['type', 'sample|example', '^check', 'guide', 'history', 'more|settings'],
    'prepalot': ['exams', 'upsc|ssc|bank', 'syllabus|mock', 'study', 'interview', 'more|menu'],
}

def adb(*a, t=90):
    try:
        return subprocess.run(['adb', *a], capture_output=True, text=True, timeout=t, errors='ignore').stdout
    except subprocess.TimeoutExpired:
        return ''

def screen():
    adb('shell', 'uiautomator', 'dump', '/sdcard/u.xml')
    try:
        root = ET.fromstring(adb('exec-out', 'cat', '/sdcard/u.xml'))
    except ET.ParseError:
        return []
    out = []
    for n in root.iter('node'):
        words = (n.get('text') or n.get('content-desc') or '').strip()
        m = re.match(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]', n.get('bounds') or '')
        if words and m and n.get('package') in (PKG, 'android', 'com.google.android.permissioncontroller'):
            x1, y1, x2, y2 = map(int, m.groups())
            if x2 > x1 and y2 > y1:
                out.append((words, (x1 + x2) // 2, (y1 + y2) // 2, n.get('package')))
    return out

def tap(pattern):
    for words, x, y, _ in screen():
        if len(words) < 60 and re.search(pattern, words, re.I) and not re.search(r'delete|sign|send|share|post|sos|buy|create|record', words, re.I):
            adb('shell', 'input', 'tap', str(x), str(y))
            print(f'  tapped "{words[:50]}"')
            return True
    return False

SHOTS = []

def show(label):
    open(f'shot{len(SHOTS)}.png', 'wb').write(subprocess.run(['adb', 'exec-out', 'screencap', '-p'], capture_output=True, timeout=60).stdout)
    SHOTS.append(f'shot{len(SHOTS)}.png')
    s = [w for w, *_ in screen()]
    print(f'--- {label}: {len(s)} texts | ' + ' | '.join(w[:40] for w in s[:14]))

for app in ['youtube', 'apps.youtube.music', 'apps.messaging', 'apps.photos', 'apps.maps', 'gm', 'calendar', 'apps.docs']:
    adb('shell', 'pm', 'disable-user', '--user', '0', 'com.google.android.' + app)
adb('shell', 'svc', 'wifi', 'disable')  # the emulator only records the mobile-data side
adb('shell', 'svc', 'data', 'enable')
if PKG:
    print(adb('install', '-g', APK, t=400).strip())
    adb('emu', 'geo', 'fix', '78.4867', '17.3850')
time.sleep(100)
print(f'LAUNCH {time.time():.0f}', flush=True)
import shutil
shutil.copyfile('/tmp/traffic.pcap', 'before.pcap')
if not PKG:
    time.sleep(240)
    sys.exit()
adb('shell', 'monkey', '-p', PKG, '-c', 'android.intent.category.LAUNCHER', '1')
time.sleep(45)
screen()
time.sleep(5)
for _ in range(3):
    if not tap('^close app$'):
        break
    time.sleep(20)
    adb('shell', 'monkey', '-p', PKG, '-c', 'android.intent.category.LAUNCHER', '1')
    time.sleep(30)
tap('^retry$')
time.sleep(10)
show('opened')
for _ in range(2):
    for p in FIRST:
        if tap(p):
            time.sleep(4)
for i, p in enumerate(TOUR[sys.argv[1]]):
    if not tap(p):
        adb('shell', 'input', 'swipe', '500', '1700', '500', '700', '400')
        time.sleep(2)
        if not tap(p):
            print(f'  not found: {p}')
            if screen():
                continue
            # nothing readable: press the bottom bar, one place after another
            adb('shell', 'input', 'tap', str(108 + 216 * (i % 5)), '2250')
    time.sleep(10)
    for q in FIRST[:7]:
        tap(q)
    show(p)
time.sleep(30)
from PIL import Image
import base64, io
ims = [Image.open(f).convert('RGB').resize((270, 600)) for f in SHOTS]
sheet = Image.new('RGB', (280 * len(ims), 600), 'magenta')
for k, im in enumerate(ims):
    sheet.paste(im, (280 * k, 0))
b = io.BytesIO()
sheet.save(b, 'JPEG', quality=55)
b = base64.b64encode(b.getvalue()).decode()
for k in range(0, len(b), 4000):
    print('SHEET', b[k:k + 4000])
