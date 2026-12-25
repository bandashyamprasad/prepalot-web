"""Checks what india.lua makes of road tags.   pip install lupa; python3 india_test.py path/to/valhalla/lua/graph.lua"""
import pathlib
import sys

import lupa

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
check('expressway that says bikes may: they may', dict(highway='motorway', motorcycle='yes'), **OPEN)
check('expressway without a direction is one-way', dict(highway='motorway'), auto_forward='true', auto_backward='false')
check('trunk road marked motorroad: no bikes, no walkers', dict(highway='trunk', motorroad='yes'), auto_forward='true', pedestrian_forward='false', **SHUT)
check('ordinary trunk road: open to bikes', dict(highway='trunk'), **OPEN)
check('flyover with motorcycle=no', dict(highway='primary', bridge='yes', motorcycle='no'), auto_forward='true', **SHUT)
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
check('steps: walkers only', dict(highway='steps'), bike_forward='false', motorcycle_forward='false', pedestrian_forward='true')
check('closed at night', dict(highway='trunk', vehicle__conditional='no @ (21:00-06:00)'), **{'motor_vehicle:conditional': 'no @ (21:00-06:00)'}, auto_forward='true')
print('all passed' if not bad else f'{bad} failed')
sys.exit(1 if bad else 0)
