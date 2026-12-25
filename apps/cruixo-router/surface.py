"""Adds surface=paved or surface=unpaved to roads that have no surface in OpenStreetMap.   surface.py list.csv in.osm.pbf out.osm.pbf"""
import sys
import osmium

S = {}
for l in open(sys.argv[1]):
    a, b = l.split(',')
    # A road can be on the list more than once, piece by piece. One unpaved piece makes it unpaved.
    if S.get(int(a)) != 'unpaved':
        S[int(a)] = 'paved' if b.strip() == 'p' else 'unpaved'
done = 0
with osmium.SimpleWriter(sys.argv[3], overwrite=True) as out:
    # Everything that is not on the list is copied without passing through Python, which would take an hour.
    fp = osmium.FileProcessor(sys.argv[2]).with_filter(osmium.filter.EntityFilter(osmium.osm.WAY)).with_filter(osmium.filter.IdFilter(S.keys())).handler_for_filtered(out)
    for o in fp:
        if 'highway' in o.tags and 'surface' not in o.tags and 'tracktype' not in o.tags:
            out.add(o.replace(tags={**dict(o.tags), 'surface': S[o.id]}))
            done += 1
        else:
            out.add(o)
print(f'{done} of {len(S)} roads got a surface')
if done < len(S) * .5:
    sys.exit('Too few roads matched. Is the list still right?')
