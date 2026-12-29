#!/bin/bash
# Called by setup.sh every 15 minutes. Does something only on cruixo-routes, never on the new machine.
# To switch the search off, add an empty file a1/OFF here.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); S=/var/lib/a1-seek
name=$(curl -fsS -m 10 -H 'Authorization: Bearer Oracle' http://169.254.169.254/opc/v2/instance/displayName) || exit 0
[ "$name" = cruixo-routes ] || exit 0
mkdir -p $S
if [ -f "$HERE/OFF" ] || [ -f $S/done ]; then
  systemctl disable --now a1-seek.service a1-seek.timer 2>/dev/null || true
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
# The first version ran from a timer.
if [ -f /etc/systemd/system/a1-seek.timer ]; then
  systemctl disable --now a1-seek.timer 2>/dev/null || true
  rm -f /etc/systemd/system/a1-seek.timer
fi
cat > $S/unit.new <<UNIT
[Unit]
After=network-online.target
Wants=network-online.target
[Service]
ExecStart=$S/venv/bin/python $S/seek.py
Environment=PYTHONUNBUFFERED=1
Restart=on-failure
RestartSec=120
Nice=19
CPUWeight=idle
IOSchedulingClass=idle
MemoryMax=300M
[Install]
WantedBy=multi-user.target
UNIT
changed=
cmp -s "$HERE/seek.py" $S/seek.py || { cp "$HERE/seek.py" $S/seek.py; changed=1; }
cmp -s $S/unit.new /etc/systemd/system/a1-seek.service || { cp $S/unit.new /etc/systemd/system/a1-seek.service; changed=1; }
systemctl daemon-reload
systemctl enable -q a1-seek.service
if [ -n "$changed" ]; then systemctl restart --no-block a1-seek.service; else systemctl start --no-block a1-seek.service; fi
