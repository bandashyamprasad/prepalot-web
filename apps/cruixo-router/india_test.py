"""Checks what india.lua makes of road tags.   pip install lupa; python3 india_test.py path/to/valhalla/lua/graph.lua"""
import pathlib
import sys

from lupa import luajit21 as lupa  # what Valhalla itself runs

lua = lupa.LuaRuntime(unpack_returned_tuples=True)
lua.execute(pathlib.Path(sys.argv[1]).read_text() + pathlib.Path(__file__).with_name('india.lua').read_text())
bad = 0


def road(**tags):
    t = {k.replace('__', ':'): v for k, v in tags.items()}
    drop, kv, *_ = lua.globals().ways_proc(lua.table_from(t), len(t))
    return None if drop == 1 else dict(kv)


def check(what, tags, **want):
    global bad
    r = road(**tags)
    got = {k: 'gone' if r is None else r.get(k) for k in want}
    if got != want:
        bad += 1
    print('ok  ' if got == want else 'FAIL', what, '' if got == want else f'wanted {want}, got {got}')


OPEN = dict(motorcycle_forward='true')
SHUT = dict(motorcycle_forward='false')
check('expressway: cars yes; two-wheelers, bicycles and walkers no', dict(highway='motorway', oneway='yes'), auto_forward='true', motorcycle_forward='false', moped_forward='false', bike_forward='false', pedestrian_forward='false')
check('its slip road too', dict(highway='motorway_link'), **SHUT)
check('expressway that says motor_vehicle=yes: still no bikes', dict(highway='motorway', motor_vehicle='yes'), auto_forward='true', **SHUT)
check('expressway that says bikes may (Hyderabad ORR, by mistake): still no', dict(highway='motorway', motorcycle='yes', name='Outer Ring Road'), **SHUT)
check('expressway with bike hours: still no', dict(highway='motorway', motorcycle__conditional='no @ (22:00-05:00)'), **{'motorcycle:conditional': None}, **SHUT)
check('expressway without a direction is one-way', dict(highway='motorway'), auto_forward='true', auto_backward='false')
check('Bengaluru-Mysuru Expressway, a trunk road marked motorroad: no bikes', dict(highway='trunk', motorroad='yes', name='Bengaluru-Mysuru Expressway'), auto_forward='true', pedestrian_forward='false', **SHUT)
check('NH44, also marked motorroad: bikes may', dict(highway='trunk', motorroad='yes', ref='NH44'), **OPEN)
check('elevated road closed to bikes at night: hours kept', dict(highway='trunk', motorcycle__conditional='no @ (22:00-05:00)'), **{'motorcycle:conditional': 'no @ (22:00-05:00)'}, **OPEN)
check('road through a dry river bed: shut in the rains', dict(highway='track', seasonal='dry_season'), **{'access:conditional': 'no @ (Jun 01-Oct 31)'})
check('ordinary trunk road: open to bikes', dict(highway='trunk'), **OPEN)
check('flyover with motorcycle=no', dict(highway='primary', bridge='yes', motorcycle='no'), auto_forward='true', **SHUT)
check('that flyover is closed to bicycles and walkers too', dict(highway='primary', bridge='yes', motorcycle='no', name='J. J. Flyover'), auto_forward='true', bike_forward='false', pedestrian_forward='false')
check('elevated road drawn without a bridge: the same', dict(highway='primary', motorcycle='no', name='Sahar Elevated Road'), bike_forward='false', pedestrian_forward='false')
check('flyover without motorcycles but with a cycle lane and a pavement: both stay open', dict(highway='primary', bridge='yes', motorcycle='no', bicycle='yes', sidewalk='both'), bike_forward='true', pedestrian_forward='true')
check('ordinary bridge: open to bicycles and walkers', dict(highway='primary', bridge='yes'), bike_forward='true', pedestrian_forward='true')
check('path closed to motorcycles: still open to bicycles and walkers', dict(highway='path', motorcycle='no', bicycle='yes'), bike_forward='true', pedestrian_forward='true')
check('flyover with two_wheeler=no', dict(highway='primary', bridge='yes', two_wheeler='no'), auto_forward='true', **SHUT)
check('one-way street', dict(highway='residential', oneway='yes'), auto_backward='false', motorcycle_backward='false', pedestrian_backward='true')
check('one-way against the drawing', dict(highway='residential', oneway='-1'), auto_forward='false', auto_backward='true')
check('one-way that bikes may ride both ways', dict(highway='residential', oneway='yes', oneway__motorcycle='no'), auto_backward='false', motorcycle_backward='true')
check('roundabout is one-way', dict(highway='primary', junction='roundabout'), auto_backward='false')
check('army road', dict(highway='unclassified', access='military'), auto_forward='gone', motorcycle_forward='gone')
check('private road: usable only at the start or end', dict(highway='service', access='private'), auto_forward='true', private='true')
check('road being built', dict(highway='construction', construction='trunk'), auto_forward='false', motorcycle_forward='false')
check('road marked as under construction', dict(highway='primary', construction='yes'), auto_forward='gone')
check('abandoned road', dict(highway='track', abandoned='yes', motor_vehicle='yes'), auto_forward='gone')
check('impassable for vehicles', dict(highway='track', smoothness='impassable'), auto_forward='false', motorcycle_forward='false', bike_forward='false', pedestrian_forward='true')
check('good surface, very bad state: the state counts', dict(highway='tertiary', surface='asphalt', smoothness='very_bad'), surface='ground')
check('bad surface, good state: the surface counts', dict(highway='tertiary', surface='gravel', smoothness='good'), surface='gravel')
check('asphalt stays asphalt', dict(highway='tertiary', surface='asphalt'), surface='asphalt')
check('track grade 4 on asphalt', dict(highway='track', surface='asphalt', tracktype='grade4'), surface='gravel')
check('village road, nothing known: rough', dict(highway='unclassified'), surface='brick')
check('village road, only smoothness=good', dict(highway='unclassified', smoothness='good'), surface=None)
check('primary road, nothing known: taken as paved', dict(highway='primary'), surface=None)
check('murram', dict(highway='unclassified', surface='murram'), surface='gravel')
check('a word nobody knows', dict(highway='residential', surface='potholes'), surface='brick')
check('through a stream', dict(highway='unclassified', surface='asphalt', ford='yes'), surface='ground')
check('lane 1.5 m wide: no cars, bikes may', dict(highway='residential', width='1.5'), auto_forward='false', **OPEN)
check('lane 1.5 m wide written with m', dict(highway='residential', width='1.5 m'), auto_forward='false')
check('width in feet is not read as metres', dict(highway='residential', width="12'"), auto_forward='true')
check('footpath: walkers only', dict(highway='path'), auto_forward='false', motorcycle_forward='false', pedestrian_forward='true')
check('a trekking route drawn as a track: walkers only', dict(highway='track', name='Pullumedu - Sabarimala Traditional Trecking Route'), auto_forward='false', motorcycle_forward='false', pedestrian_forward='true')
check('Swami Ayyappan Road up to Sabarimala: walkers only', dict(highway='unclassified', name='Swami Ayyappan Road', access='permissive', surface='concrete'), auto_forward='false', motorcycle_forward='false', bike_forward='false', pedestrian_forward='true')
check('a street of that name in a town', dict(highway='residential', name='Swami Ayyappan Road'), auto_forward='true')
check('a trek road where motors may go', dict(highway='track', name='Trek Road', motor_vehicle='yes'), auto_forward='true')
check('an ordinary farm track', dict(highway='track', name='Canal Road'), auto_forward='true')
check('steps: walkers only', dict(highway='steps'), bike_forward='false', motorcycle_forward='false', pedestrian_forward='true')
check('closed at night', dict(highway='trunk', vehicle__conditional='no @ (21:00-06:00)'), **{'motor_vehicle:conditional': 'no @ (21:00-06:00)'}, auto_forward='true')
n = dict(lua.globals().nodes_proc(lua.table_from({'barrier': 'barricade'}), 1)[1])
ok = n['access_mask'] & 1 == 0 and n['access_mask'] & 1024 == 0 and n['access_mask'] & 2 == 2
bad += not ok
print('ok  ' if ok else 'FAIL', 'barricade: walkers only', '' if ok else n)
# Names: Latin letters where the map has them, the local name otherwise.
def names(what, want, node=False, **tags):
    global bad
    t = {k.replace('__', ':'): v for k, v in tags.items()}
    if not node: t['highway'] = 'primary'
    _, kv, *_ = (lua.globals().nodes_proc if node else lua.globals().ways_proc)(lua.table_from(t), len(t))
    kv = dict(kv); got = {k: v for k, v in kv.items() if k.split(':')[0] in ('name', 'official_name', 'destination') and v is not None}
    if got != want: bad += 1
    print('ok  ' if got == want else 'FAIL', 'name:', what, '' if got == want else f'wanted {want}, got {got}')
names('Urdu, with an English one', {'name': 'Naya Pul'}, name='نیا پل', name__en='Naya Pul', name__ur='نیا پل', name__te='నయా పుల్')
names('English, with Urdu and Telugu beside it', {'name': 'Purana Pul'}, name='Purana Pul', name__ur='پرانا پل', name__te='పురానాపూల్')
names('both in one', {'name': 'Main Road'}, name='Main Road (మెయిన్ రోడ్)')
names('both with a stroke', {'name': 'Station Road'}, name='स्टेशन रोड / Station Road')
names('only Telugu: stays, with its language', {'name': 'గాంధీ రోడ్డు', 'name:te': 'గాంధీ రోడ్డు'}, name='గాంధీ రోడ్డు', name__te='గాంధీ రోడ్డు')
names('a Latin letter among Telugu is no name', {'name': 'M గాంధీ రోడ్డు'}, name='M గాంధీ రోడ్డు')
names('accents are Latin', {'name': 'Rue Dumas – Café'}, name='Rue Dumas – Café')
names('an English name stays as it is', {'name': '100 Feet Road'}, name='100 Feet Road', name__en='Hundred Feet Road')
names('no name, English only', {'name': 'Ring Road'}, name__en='Ring Road')
names('signs', {'destination': 'Warangal;Uppal', 'destination:ref': 'NH163'}, destination='Warangal;Uppal', destination__te='వరంగల్', destination__ref='NH163')
names('official name in Hindi goes when there is a Latin one', {'name': 'Rajpath'}, name='Rajpath', official_name='राजपथ')
names('a crossing', {'name': 'Charminar'}, node=True, name='چارمینار', name__en='Charminar', highway='traffic_signals')
print('all passed' if not bad else f'{bad} failed')
sys.exit(1 if bad else 0)
