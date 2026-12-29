"""names.py <roads.osm.pbf> <out.json>: the other names of places in India (old, short, local, in Indian scripts), from OpenStreetMap, for Cruixo's search.
One entry per place: n usual name, a other names, lat, lng, s state (filled in later when it is known), k kind, p people, src."""
import json, re, sys
import osmium
LANGS = "en hi te ta kn ml mr bn gu pa or as ur kok sa".split()
KEYS = ["name", "alt_name", "old_name", "loc_name", "short_name", "official_name", "nat_name", "int_name", "alt_name:en", "old_name:en", "short_name:en", "official_name:en"] + [f"name:{l}" for l in LANGS]
SIGHT = {("amenity", "place_of_worship"), ("tourism", "attraction"), ("historic", "fort"), ("historic", "monument"), ("historic", "castle"), ("natural", "peak"), ("natural", "beach"), ("waterway", "waterfall"), ("waterway", "dam"), ("aeroway", "aerodrome"), ("boundary", "national_park"), ("boundary", "protected_area"), ("leisure", "nature_reserve")}
out, seen = [], 0
def take(o, lat, lng):
    t = dict(o.tags); place = t.get("place"); kind = None
    if place in ("city", "town"): kind = place
    elif place in ("village", "suburb", "hamlet", "locality", "island") and ("wikidata" in t or "wikipedia" in t): kind = place
    elif "wikidata" in t or "wikipedia" in t: kind = next((v for k, v in SIGHT if t.get(k) == v), None)
    if not kind: return
    name = t.get("name:en") or t.get("name") or ""
    if not re.search("[A-Za-z]", name): return
    a = []
    for k in KEYS:
        for v in re.split(r"\s*;\s*", t.get(k, "")):
            v = v.strip()
            if v and len(v) < 60 and v.lower() != name.lower() and v not in a: a.append(v)
    if not a: return
    try: p = int(re.sub(r"\D", "", t.get("population", "")) or 0)
    except ValueError: p = 0
    e = {"n": name, "a": a, "lat": round(lat, 4), "lng": round(lng, 4), "k": {"place_of_worship": "temple"}.get(kind, kind) if t.get("religion", "hindu") == "hindu" else kind, "src": "osm:" + {"n": "node", "w": "way", "r": "relation", "a": "area"}[o.type_str()] + "/" + str(o.orig_id() if o.is_area() else o.id)}
    if p: e["p"] = p
    if t.get("wikidata"): e["w"] = t["wikidata"]
    out.append(e)
keys = ["place", "wikidata", "wikipedia"]
fp = osmium.FileProcessor(sys.argv[1]).with_locations().with_filter(osmium.filter.KeyFilter(*keys))
for o in fp:
    if o.is_node(): take(o, o.location.lat, o.location.lon)
    elif o.is_way():
        L = [n.location for n in o.nodes if n.location.valid()]
        if L: take(o, sum(x.lat for x in L) / len(L), sum(x.lon for x in L) / len(L))
# Which state is it in? From the state borders of the same map.
import shapely, shapely.wkb
wkb, states = osmium.geom.WKBFactory(), []
border = osmium.filter.TagFilter(("admin_level", "4"))
for o in osmium.FileProcessor(sys.argv[1]).with_areas(border).with_filter(osmium.filter.EntityFilter(osmium.osm.AREA)).with_filter(border):
    n = o.tags.get("name:en") or o.tags.get("name")
    if n and o.tags.get("boundary") == "administrative":
        try: states.append((n, shapely.wkb.loads(wkb.create_multipolygon(o), hex=True)))
        except Exception as x: print("no border for", n, x)
print(len(states), "borders:", ", ".join(sorted(n for n, _ in states)))
tree = shapely.STRtree([g for _, g in states]) if states else None
for e in out:
    if tree is None: break
    hit = tree.query(shapely.Point(e["lng"], e["lat"]), predicate="within")
    if len(hit): e["s"] = states[min(hit, key=lambda i: states[i][1].area)][0]
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False, separators=(",", ":"))
from collections import Counter
print(len(out), "places", Counter(e["k"] for e in out).most_common(20))
