#!/bin/bash
set -x
cd "$(dirname "$0")"
mkdir -p out work
if [ "$1" = explore ]; then
  git clone --depth 1 https://github.com/makehumancommunity/mpfb2 work/mpfb2 || true
  find work/mpfb2 -maxdepth 3 -not -path '*/.git*' | head -150
  du -sh work/mpfb2/src/mpfb/data 2>/dev/null
  curl -sL https://api.github.com/repos/makehumancommunity/mpfb2/releases | python -c "import json,sys;[print(r['tag_name'],[a['name'] for a in r['assets']]) for r in json.load(sys.stdin)[:5]]"
  curl -sL https://api.github.com/orgs/makehumancommunity/repos?per_page=100 | python -c "import json,sys;[print(r['name'],r['size']) for r in json.load(sys.stdin)]"
  git clone --depth 1 https://github.com/makehumancommunity/makehuman-system-assets work/sysassets || true
  ls work/sysassets | head -50
  python -c "import bpy;print(bpy.app.version_string)"
  exit 0
fi
