# Opens one installed app, taps through its main screens and prints what was reached.
# Nothing is created, sent or posted: only tabs, menus and reading screens are tapped.
import re, subprocess, sys, time, xml.etree.ElementTree as ET

PKG, APK = {
    'cruixo': 'in.cruixo.app', 'morcket': 'in.morcket.app', 'swara': 'in.swarashuddhi.app',
    'ingresense': 'in.ingresense.app', 'prepalot': 'in.prepalot.app', 'none': ''}[sys.argv[1]], sys.argv[2] if len(sys.argv) > 2 else ''
FIRST = ['^skip', '^got it', '^continue$', '^not now', '^ok$', '^i agree', '^agree$', '^close$', '^later', '^done$', '^start$']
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
        if words and m:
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

def show(label):
    s = [w for w, *_ in screen()]
    print(f'--- {label}: {len(s)} texts | ' + ' | '.join(w[:40] for w in s[:14]))

if not PKG:
    time.sleep(240)
    sys.exit()
print(adb('install', '-g', APK, t=400).strip())
adb('emu', 'geo', 'fix', '78.4867', '17.3850')
adb('shell', 'monkey', '-p', PKG, '-c', 'android.intent.category.LAUNCHER', '1')
time.sleep(35)
show('opened')
for _ in range(2):
    for p in FIRST:
        if tap(p):
            time.sleep(4)
for p in TOUR[sys.argv[1]]:
    if not tap(p):
        adb('shell', 'input', 'swipe', '500', '1700', '500', '700', '400')
        time.sleep(2)
        if not tap(p):
            print(f'  not found: {p}')
            continue
    time.sleep(10)
    for q in FIRST[:6]:
        tap(q)
    show(p)
time.sleep(30)
