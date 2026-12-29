"""Real places in India where a wrong answer would be dangerous or against the law. A map that gets one of them wrong is never handed to the server.
places.py http://localhost:8003      Asks a running Valhalla. Needs nothing but Python."""
import json
import sys
import urllib.error
import urllib.request

URL = sys.argv[1]
bad = 0


def ask(what, q):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(f'{URL}/{what}', json.dumps(q).encode()), timeout=60))
    except urllib.error.HTTPError as e:
        return json.load(e)


def say(ok, what, got):
    global bad
    bad += not ok
    print('ok  ' if ok else 'FAIL', what, '' if ok else got)


def place(lat, lon, name, what, vehicle, may, by='auto'):
    """The road with this name at this place: may this vehicle use it?"""
    r = ask('locate', {'locations': [{'lat': lat, 'lon': lon, 'radius': 40}], 'costing': by, 'verbose': True})
    e = [x for x in (r[0].get('edges') or [] if isinstance(r, list) else []) if any(name.lower() in n.lower() for n in x['edge_info'].get('names', []))]
    got = [(x['edge']['access'][vehicle]) for x in e]
    say(bool(got) and all(g == may for g in got), f'{what}: {vehicle} {"may" if may else "may not"}', got or 'road not found there')


def km(a, b, vehicle, at=None, **options):
    q = {'locations': [{'lat': p[0], 'lon': p[1]} for p in (a, b)], 'costing': vehicle, 'costing_options': {vehicle: options}, 'directions_type': 'none'}
    if at:
        q['date_time'] = {'type': 3, 'value': at}
    s = ask('route', q).get('trip', {}).get('summary', {})
    return s.get('length', 0), s.get('has_highway')


# ---- roads closed to two-wheelers ----
for lat, lon, name, what in (
    (17.4348589, 78.3613566, 'Outer Ring Road', 'Hyderabad ORR at Gachibowli, marked "bikes may" by mistake'),
    (17.3605137, 78.6754745, 'Outer Ring Road', 'Hyderabad ORR in the east'),
    (17.3984627, 78.4439172, 'Narasimha Rao', 'PVNR Expressway, Hyderabad'),
    (18.9543315, 72.8329604, 'Flyover', 'J. J. Flyover, Mumbai'),
    (19.0379673, 72.8175155, 'Sea Link', 'Bandra Worli Sea Link, Mumbai'),
    (19.1005791, 72.8547396, 'Sahar Elevated', 'Sahar Elevated Road, Mumbai'),
    (12.5492876, 76.9632719, 'Expressway', 'Bengaluru-Mysuru Expressway'),
    (12.7711248, 77.3513839, 'Expressway', 'the same expressway where the map says nothing about bikes'),
):
    place(lat, lon, name, what, 'car', True)
    place(lat, lon, name, what, 'motorcycle', False)
    place(lat, lon, name, what, 'bicycle', False)

AIR, GACHI = (17.2403, 78.4294), (17.4401, 78.3489)
for v in ('motorcycle', 'motor_scooter', 'bicycle', 'pedestrian'):
    d, hw = km(GACHI, AIR, v)
    say(25 < d < 60 and not hw, f'Gachibowli to the airport, {v}: a road that is not the ORR', (d, hw))
d, hw = km(GACHI, AIR, 'auto')
say(25 < d < 50 and hw, 'Gachibowli to the airport, car: may take the ORR', (d, hw))
d, hw = km((17.4348589, 78.3613566), AIR, 'motorcycle')
say(25 < d < 60 and not hw, 'a bike whose start is right on the ORR is put on the road beside it', (d, hw))

# ---- one way ----
P, Q = (17.3984627, 78.4439172), (17.3922939, 78.4309268)
d = sorted((km(P, Q, 'auto')[0], km(Q, P, 'auto')[0]))
say(d[0] > .8 and d[1] > .8, 'PVNR Expressway both ways: a route each way, none against the traffic', d)

# ---- army roads ----
for lat, lon, way in ((17.4833946, 78.516087, 147998575), (17.3508246, 78.3738954, 429262433)):
    for v in ('auto', 'motorcycle', 'bicycle', 'pedestrian'):
        r = ask('locate', {'locations': [{'lat': lat, 'lon': lon, 'radius': 40}], 'costing': v, 'verbose': True})
        near = [x['edge_info'].get('way_id') for x in (r[0].get('edges') or [] if isinstance(r, list) else [])]
        say(way not in near and None not in near, f'army road in Hyderabad: {v} may not', near)

# ---- closed at night ----
A, B = (11.5665, 77.1397), (11.6720, 77.1250)
day, night = km(A, B, 'motorcycle', '2027-01-10T12:00')[0], km(A, B, 'motorcycle', '2027-01-10T23:30')[0]
say(8 < day < 45 and (night == 0 or night > day + 20), 'Dhimbam ghat (NH948), closed from 9 at night: open at noon, not at half past eleven', (day, night))

# ---- on foot ----
d, _ = km((9.4096, 77.0700), (9.4346, 77.0813), 'pedestrian')
say(3 < d < 8, 'Pamba to Sabarimala on foot: the path up the hill', d)
r = ask('locate', {'locations': [{'lat': 9.4346, 'lon': 77.0813, 'radius': 300}], 'costing': 'motorcycle', 'verbose': True})
say(477288617 not in [x['edge_info'].get('way_id') for x in (r[0].get('edges') or [] if isinstance(r, list) else [])], 'Swami Ayyappan Road: no motorcycles', '')
d, _ = km((9.4096, 77.0700), (9.4346, 77.0813), 'pedestrian', shortest=True)
say(3 < d < 8, 'the shortest way up too', d)

# ---- ghat road open to Ooty's own vehicles only ----
for v in ('auto', 'motorcycle'):
    d = km((11.5667, 76.6430), (11.4386, 76.6870), v, shortest=True)[0]
    say(d > 45, f'Theppakadu to Ooty, {v}: by Gudalur, not up the Kallatty ghat', d)

# ---- shortest really is the shortest ----
for a, b, what in (((17.4948, 78.3996), (17.3616, 78.4747), 'Kukatpally to Charminar'), ((17.3850, 78.4867), (17.9689, 79.5941), 'Hyderabad to Warangal')):
    for v in ('auto', 'motorcycle', 'bicycle', 'pedestrian'):
        s, n = km(a, b, v, shortest=True, disable_hierarchy_pruning=what.startswith("K"))[0], km(a, b, v)[0]
        say(0 < s <= n + .05, f'{what}, {v}: shortest {s} km, normal {n} km', '')

# ---- names in Latin letters: the bridges of old Hyderabad ---- Only shown, because a mapper may rename a bridge any day.
for lat, lon, what in ((17.3717, 78.4767, 'Naya Pul'), (17.3680, 78.4600, 'Purana Pul'), (17.3757, 78.4867, 'Chaderghat')):
    r = ask('locate', {'locations': [{'lat': lat, 'lon': lon, 'radius': 250}], 'costing': 'auto', 'verbose': True})
    n = sorted({n for x in (r[0].get('edges') or [] if isinstance(r, list) else []) for n in x['edge_info'].get('names', [])})
    print('look' if any(ord(c) > 0x36F and not 0x1E00 <= ord(c) < 0x2100 for m in n for c in m) else 'ok  ', f'names near {what}:', '; '.join(n))

print('places: all passed' if not bad else f'places: {bad} failed')
sys.exit(1 if bad else 0)
