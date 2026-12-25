#!/bin/bash
# Builds a fresh India map beside the live one, tests it, then swaps. The live map stays when anything fails.
set -euo pipefail
exec 9>/run/router-build.lock; flock -n 9 || exit 0
IMG=$1; D=/srv/router; N=$D/map-$(date -u +%Y%m%d%H%M); LIVE=$(readlink -f $D/live 2>/dev/null || true); STEP=download; T=$(date +%s)
say() { jq -n --arg m "$(basename "${LIVE:-none}")" --arg b "$1" --arg t "$(date -u +%FT%TZ)" '{map:$m,build:$b,at:$t}' > $D/www/health; }
trap 'say "FAILED at: $STEP"; docker rm -f build trial >/dev/null 2>&1; rm -rf "$N"' ERR
docker rm -f build trial >/dev/null 2>&1 || true
for x in $D/map-*; do [ -d "$x" ] && [ "$x" != "$LIVE" ] && rm -rf "$x"; done
mkdir -p "$N"; chmod 777 "$N"; say "downloading"
U=https://download.geofabrik.de/asia/india-latest.osm.pbf
curl -fsSL --retry 5 -o "$N/india-latest.osm.pbf" $U; curl -fsSL --retry 5 $U.md5 | (cd "$N" && md5sum -c - >/dev/null)
STEP=build; say "building"
docker run --rm --name build --cpus 1.7 --memory 9g --memory-swap 9g --log-opt max-size=5m -v "$N:/custom_files" -e server_threads=2 -e serve_tiles=False $IMG >/dev/null 2>&1
rm -f "$N"/*.pbf; rm -rf "$N/valhalla_tiles"; [ -s "$N/valhalla_tiles.tar" ]
STEP=trial; say "testing"
docker run -d --name trial --log-driver none --memory 3g -p 127.0.0.1:8003:8002 -v "$N:/custom_files" -e use_tiles_ignore_pbf=True -e server_threads=1 $IMG >/dev/null
for i in $(seq 60); do curl -fsS -m 5 localhost:8003/status >/dev/null 2>&1 && break; sleep 5; done
# start, end, vehicle, shortest and longest believable distance in km
while read -r a b c d v lo hi; do
  km=$(curl -fsS -m 60 localhost:8003/route --data "{\"locations\":[{\"lat\":$a,\"lon\":$b},{\"lat\":$c,\"lon\":$d}],\"costing\":\"$v\"}" | jq .trip.summary.length)
  awk -v k="$km" -v l="$lo" -v h="$hi" 'BEGIN{exit !(k>l && k<h)}'
done <<R
17.4948 78.3996 17.3616 78.4747 motorcycle 14 40
12.9716 77.5946 13.0827 80.2707 auto 300 420
28.6139 77.2090 27.1767 78.0081 motor_scooter 180 300
22.5726 88.3639 22.5958 88.2636 pedestrian 8 25
R
docker rm -f trial >/dev/null
STEP=swap; ln -sfn "$N" $D/live; LIVE=$N; trap - ERR
flock -u 9; bash "$(dirname "$0")/setup.sh"; say "done in $(( ($(date +%s)-T)/60 )) min"
