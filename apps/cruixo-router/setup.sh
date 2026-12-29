#!/bin/bash
# Runs every 15 minutes on the route machine, from router-pull. Safe to run again and again.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); D=/srv/router; IMG=$(cat "$HERE/image")
mkdir -p $D/www $D/caddy
exec 9>/run/router-setup.lock; flock -n 9 || exit 0
# The small machine has 1 GB of memory, so it gets room on the disk to fall back on.
if [ ! -f /swapfile ]; then fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && echo '/swapfile none swap sw 0 0' >> /etc/fstab; fi
swapon -a || true
# Look for something new every 15 minutes.
if ! grep -q 15min /etc/systemd/system/router-pull.timer; then sed -i 's/OnUnitActiveSec=.*/OnUnitActiveSec=15min/' /etc/systemd/system/router-pull.timer; systemctl daemon-reload; systemctl restart router-pull.timer; fi
[ -f $D/www/health ] || echo '{"map":null,"state":"not started"}' > $D/www/health

# Only Cloudflare may reach port 443. Oracle's own rule list ends in "reject", so ours goes in front of it.
if curl -fsS --retry 3 https://www.cloudflare.com/ips-v4 -o /tmp/cf && [ "$(grep -cE '^[0-9.]+/[0-9]+$' /tmp/cf)" -ge 10 ]; then
  iptables -N CF443 2>/dev/null || true; iptables -F CF443
  while read -r r || [ -n "$r" ]; do [ -n "$r" ] && iptables -A CF443 -s "$r" -j ACCEPT; done < /tmp/cf
  iptables -A CF443 -j DROP
  iptables -C INPUT -p tcp --dport 443 -j CF443 2>/dev/null || iptables -I INPUT 1 -p tcp --dport 443 -j CF443
fi

# Starts a container, or starts it again when its settings changed.
run() { local n=$1 h; shift; h=$(echo "$*" | cat - ${EXTRA:-/dev/null} | md5sum | cut -c1-12)
  [ "$(docker inspect -f '{{.State.Running}} {{index .Config.Labels "h"}}' "$n" 2>/dev/null)" = "true $h" ] && return 0
  docker rm -f "$n" >/dev/null 2>&1 || true; docker run -d --name "$n" --restart unless-stopped --label h="$h" "$@" >/dev/null; }

cp "$HERE/Caddyfile" $D/caddy/Caddyfile
EXTRA=$D/caddy/Caddyfile run web --network host --memory 256m --log-opt max-size=5m -v $D/caddy:/etc/caddy -v $D/www:/www:ro -v caddy_data:/data caddy:2
MEM=$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo); [ "$MEM" -gt 4000 ] && LIM=4000m || LIM=650m
# No log for the route server: its log would hold people's start and end points.
router() { run router --log-driver none --memory $LIM -p 127.0.0.1:8002:8002 -v "$1:/custom_files" -e use_tiles_ignore_pbf=True -e server_threads="$(nproc)" "$IMG"; }
say() { jq -n --arg m "$(basename "$(readlink $D/live 2>/dev/null || echo none)")" --arg s "$1" --arg t "$(date -u +%FT%TZ)" '{map:$m,state:$s,at:$t}' > $D/www/health; }
works() { for _ in $(seq 60); do
  km=$(curl -fsS -m 20 localhost:8002/route --data '{"locations":[{"lat":17.4948,"lon":78.3996},{"lat":17.3616,"lon":78.4747}],"costing":"motorcycle","costing_options":{"motorcycle":{"exclude_highways":true}}}' 2>/dev/null | jq -r '.trip.summary.length // 0 | floor' 2>/dev/null) || km=0
  [ "${km:-0}" -gt 10 ] && return 0; sleep 5; done; return 1; }

LIVE=; if [ -d $D/live/ ]; then LIVE=$(readlink -f $D/live); router "$LIVE"; fi

# A new map? It is built and tested on GitHub every Monday (.github/workflows/apps-cruixo-map.yml) and only unpacked here.
G=https://github.com/bandashyamprasad/prepalot-web/releases/download
fetch() (
  cd "$1/in" && curl -fsSL --retry 5 -o parts.txt "$G/$2/parts.txt" || return 1
  for f in $(awk '{print $2}' parts.txt); do [[ "$f" =~ ^india\.tar\.zst\.[a-z]+$ ]] && curl -fsSL --retry 5 -o "$f" "$G/$2/$f" || return 1; done
  sha256sum -c --quiet parts.txt && cat india.tar.zst.* | nice zstd -dcq | tar -xf - -C .. && [ -s ../valhalla_tiles.tar ]
)
NEW=$(curl -fsSL --retry 3 $G/cruixo-map/current.txt | tr -d '[:space:]') || NEW=
if [[ "$NEW" =~ ^cruixo-map-[0-9]+$ ]] && [ "$NEW" != "$(basename "${LIVE:-none}")" ] && [ "$NEW" != "$(cat $D/bad 2>/dev/null)" ]; then
  for x in $D/cruixo-map-*; do [ -d "$x" ] && [ "$x" != "$LIVE" ] && rm -rf "$x"; done
  N=$D/$NEW; mkdir -p "$N/in"; say "fetching $NEW"
  if fetch "$N" "$NEW"; then
    rm -rf "$N/in"; chmod -R a+rwX "$N"; ln -sfn "$N" $D/live; router "$N"
    if works; then say ok; for x in $D/cruixo-map-*; do [ "$x" = "$N" ] || rm -rf "$x"; done
    elif [ -n "$LIVE" ]; then ln -sfn "$LIVE" $D/live; router "$LIVE"; echo "$NEW" > $D/bad; say "$NEW did not answer, kept the old map"; else say "$NEW did not answer"; fi
  else rm -rf "$N"; say "could not fetch $NEW"; fi
fi

# The search for the bigger free machine (see README). Its trouble must never stop the route server.
bash "$HERE/a1/install.sh" || echo "a1 search: setup failed, will try again"
