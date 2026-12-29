#!/bin/bash
# Called by setup.sh every 15 minutes. Does something only on cruixo-routes, never on the new machine.
# To switch the search off, add an empty file a1/OFF here.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); S=/var/lib/a1-seek
name=$(curl -fsS -m 10 -H 'Authorization: Bearer Oracle' http://169.254.169.254/opc/v2/instance/displayName) || exit 0
[ "$name" = cruixo-routes ] || exit 0
mkdir -p $S
if [ -f "$HERE/OFF" ] || [ -f $S/done ]; then
  systemctl disable --now a1-seek.timer 2>/dev/null || true
  [ -f $S/done ] || rm -f /srv/router/www/a1
  exit 0
fi
# Oracle's Python library, installed once. Gently, so that routes are not slowed.
VER=2.195.1
if [ "$(cat $S/ok 2>/dev/null)" != "$VER" ]; then
  python3 -c 'import ensurepip' 2>/dev/null || { apt-get update -qq && nice -n 19 apt-get install -y -qq python3-venv >/dev/null; }
  nice -n 19 python3 -m venv $S/venv
  nice -n 19 ionice -c 3 $S/venv/bin/pip install -q --no-cache-dir --no-compile "oci==$VER"
  echo "$VER" > $S/ok
fi
cp "$HERE/seek.py" $S/seek.py
cat > /etc/systemd/system/a1-seek.service <<UNIT
[Unit]
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=$S/venv/bin/python $S/seek.py
Nice=19
CPUWeight=idle
IOSchedulingClass=idle
MemoryMax=300M
TimeoutStartSec=10min
UNIT
cat > /etc/systemd/system/a1-seek.timer <<UNIT
[Timer]
OnActiveSec=1min
OnUnitInactiveSec=5min
RandomizedDelaySec=60
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable -q --now a1-seek.timer
