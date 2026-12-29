#!/bin/bash
# get-roads.sh <folder>: puts today's roads of India in <folder>/roads.osm.pbf, or finds that nothing has changed.
# We keep our own copy of the roads in the release "cruixo-map" and add each day's changes to it, a few MB from Geofabrik.
# The whole file, 1.6 GB, is fetched from Geofabrik only once a month, so their free server is not loaded for nothing.
# Writes to $GITHUB_ENV: BUILD (yes or no). Leaves <folder>/roads.txt, which goes out with the map.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); W=$1; OURS=${OURS:-https://github.com/$GH_REPO/releases/download}; GEO=https://download.geofabrik.de/asia; AREA=${AREA:-india}
mkdir -p "$W"; cd "$W"
val() { sed -n "s/^$1=//p" "${2:-old.txt}" 2>/dev/null | head -1; }
curl -fsSL --retry 5 -o surface.csv "$OURS/cruixo-surface/surface.csv"
curl -fsSL --retry 5 -o old.txt "$OURS/cruixo-map/roads.txt" || : > old.txt
RULES=$(cat "$HERE/india.lua" "$HERE/surface.py" "$HERE/image" surface.csv | sha256sum | cut -c1-16)
LATEST=$(curl -fsSL --connect-timeout 20 --retry 3 "$GEO/$AREA-updates/state.txt" | sed -n 's/^sequenceNumber=//p') || LATEST=
echo "we have: day $(val seq) of $(val date), whole copy of $(val whole). Geofabrik has: day ${LATEST:-unknown}"
if [ "${FORCE:-}" != true ] && [ "$RULES" = "$(val rules)" ] && { [ -z "$LATEST" ] || [ "$LATEST" = "$(val seq)" ]; }; then
  echo "nothing new, no map to build"; echo "BUILD=no" >> "$GITHUB_ENV"; exit 0; fi

get() { rm -f "$2"; for _ in 1 2 3 4; do curl -fsSL -C - --connect-timeout 20 --speed-limit 3000000 --speed-time 60 -o "$2" "$1" && break; ls -l "$2" || true; sleep 5; done
  echo "$(curl -fsSL --connect-timeout 20 --retry 2 "$1.md5" | cut -c1-32)  $2" | md5sum -c - && echo "from $1" && return 0; rm -f "$2"; return 1; }
daily() { # our own copy plus the changes since
  [ -n "$(val sha)" ] && curl -fsSL --retry 5 -o had.osm.pbf "$OURS/cruixo-map/roads.osm.pbf" && echo "$(val sha)  had.osm.pbf" | sha256sum -c - || return 1
  if [ -z "$LATEST" ] || [ "$LATEST" = "$(val seq)" ]; then mv had.osm.pbf roads.osm.pbf
  else pyosmium-up-to-date -v -s 1000 -o roads.osm.pbf had.osm.pbf && rm had.osm.pbf || { rm -f had.osm.pbf roads.osm.pbf; return 1; }; fi
  WHOLE=$(val whole); echo "our copy, with the changes since added"; }
whole() { get "$GEO/$AREA-latest.osm.pbf" roads.osm.pbf && WHOLE=$(date -u +%F); }
AGE=$(( ($(date +%s) - $(date -d "$(val whole | grep . || echo 2000-01-01)" +%s)) / 86400 ))
if [ "$AGE" -lt 30 ]; then daily || whole; else whole || daily; fi || {
  # Some of GitHub's machines can't reach Geofabrik. The copy at OpenStreetMap France can't take the daily changes, so the next run starts afresh.
  get https://download.openstreetmap.fr/extracts/asia/$AREA.osm.pbf roads.osm.pbf && WHOLE=2000-01-01; }
python3 - <<P > roads.txt
import osmium.replication as r
h = r.get_replication_header("roads.osm.pbf")
print(f"date={h.timestamp:%Y-%m-%dT%H:%MZ}" if h.timestamp else "date=")
print(f"seq={h.sequence if 'geofabrik' in (h.url or '') else ''}")
P
{ echo "whole=$WHOLE"; echo "rules=$RULES"; echo "sha=$(sha256sum roads.osm.pbf | cut -c1-64)"; } >> roads.txt
cat roads.txt; ls -l roads.osm.pbf; [ -n "$(val date roads.txt)" ]
echo "BUILD=yes" >> "$GITHUB_ENV"
