#!/bin/bash
# Serves a finished map for a moment, with as little memory and processor as Oracle's small free machine has, and asks for routes that have to come out right.
# trial.sh <folder> <image>
set -euo pipefail
docker rm -f trial >/dev/null 2>&1 || true
# Motorcycles are kept off motorways with a rule that Valhalla refuses until it is allowed here.
sudo chmod -R a+rw "$1"; jq '.service_limits.allow_hard_exclusions=true | .service_limits.max_distance_disable_hierarchy_culling=100000 | .service_limits.motorcycle.max_distance=5000000 | .service_limits.motor_scooter.max_distance=5000000' "$1/valhalla.json" > /tmp/v.json; cat /tmp/v.json > "$1/valhalla.json"
docker run -d --name trial --cpus .5 --memory 600m --memory-swap 600m -p 127.0.0.1:8003:8002 -v "$1:/custom_files" -e use_tiles_ignore_pbf=True -e server_threads=1 "$2" >/dev/null
for i in $(seq 60); do curl -fsS -m 5 localhost:8003/status >/dev/null 2>&1 && break; sleep 3; done
BAD=0; ask() { curl -s -m 60 -o /tmp/r.json -w '%{time_total}' localhost:8003/route --data "$1"; }
# start, end, vehicle, shortest and longest believable distance in km, what it is
while read -r a b c d v lo hi x name; do
  o='{}'; [ "$x" = nomotorway ] && o='{"exclude_highways":true}'
  t=$(ask "{\"locations\":[{\"lat\":$a,\"lon\":$b},{\"lat\":$c,\"lon\":$d}],\"costing\":\"$v\",\"costing_options\":{\"$v\":$o}}")
  read -r km min hw < <(jq -r '[.trip.summary.length//0, ((.trip.summary.time//0)/60|round), .trip.summary.has_highway//"-"]|@tsv' /tmp/r.json)
  if awk -v k="$km" -v l="$lo" -v h="$hi" 'BEGIN{exit !(k>l && k<h)}' && ! { [ "$x" = nomotorway ] && [ "$hw" = true ]; }; then r=ok; else r=FAIL; BAD=1; fi
  echo "$r $name, $v $x: $km km, $min min, motorway $hw, answered in $t s $(jq -c '.error//empty' /tmp/r.json)"
done <<R
17.4948 78.3996 17.3616 78.4747 auto 14 40 - Kukatpally to Charminar
17.4948 78.3996 17.3616 78.4747 bicycle 14 40 - Kukatpally to Charminar
17.4948 78.3996 17.3616 78.4747 pedestrian 12 35 - Kukatpally to Charminar
17.2403 78.4294 17.4401 78.3489 auto 22 50 - Shamshabad to Gachibowli
17.2403 78.4294 17.4401 78.3489 motorcycle 22 55 nomotorway Shamshabad to Gachibowli
17.3850 78.4867 12.9716 77.5946 motorcycle 500 750 nomotorway Hyderabad to Bengaluru
28.6139 77.2090 27.1767 78.0081 auto 180 280 - Delhi to Agra
28.6139 77.2090 27.1767 78.0081 motorcycle 180 280 nomotorway Delhi to Agra
19.0760 72.8777 18.5204 73.8567 auto 130 190 - Mumbai to Pune
32.2432 77.1892 32.2276 78.0710 auto 140 260 - Manali to Kaza
9.4096 77.0700 9.4346 77.0813 pedestrian 3 12 - Pamba to Sabarimala
28.6139 77.2090 8.0883 77.5385 auto 2500 3200 - Delhi to Kanyakumari
R
python3 "$(dirname "$0")/places.py" http://localhost:8003 || BAD=1
docker stats --no-stream trial; docker inspect -f 'out of memory: {{.State.OOMKilled}}' trial; docker rm -f trial >/dev/null; exit $BAD
