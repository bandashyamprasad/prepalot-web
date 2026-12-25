#!/bin/bash
# Runs every hour on the route machine, from router-pull. Safe to run again and again.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); D=/srv/router; IMG=ghcr.io/valhalla/valhalla-scripted:3.9.3
mkdir -p $D/www $D/caddy; [ -f $D/www/health ] || echo '{"map":null,"build":"not started"}' > $D/www/health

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
# No log for the route server: its log would hold people's start and end points.
if [ -e $D/live ]; then run router --log-driver none --memory 6g --cpus 2 -p 127.0.0.1:8002:8002 -v "$(readlink -f $D/live):/custom_files" -e use_tiles_ignore_pbf=True -e server_threads=2 $IMG; fi

cat > /etc/systemd/system/router-build.service <<S
[Service]
Type=oneshot
ExecStart=/bin/bash $HERE/build.sh $IMG
Nice=15
S
cat > /etc/systemd/system/router-build.timer <<S
[Timer]
OnCalendar=Sun *-*-* 20:30:00 UTC
Persistent=true
[Install]
WantedBy=timers.target
S
systemctl daemon-reload; systemctl enable --now router-build.timer
[ -e $D/live ] || systemctl start --no-block router-build.service
