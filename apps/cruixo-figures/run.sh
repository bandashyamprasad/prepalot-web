#!/bin/bash
cd "$(dirname "$0")"
mkdir -p out work
if [ "$1" = explore ]; then
  git clone -q --depth 1 https://github.com/makehumancommunity/mpfb2 work/mpfb2
  M=work/mpfb2
  cat $M/test/execute_tests_headless.bash; cat $M/test/README.md | head -60; sed -n 1,80p $M/test/tests/conftest.py
  cat $M/src/mpfb/blender_manifest.toml
  curl -sL https://static.makehumancommunity.org/assets/assetpacks/makehuman_system_assets.html | sed 's/<[^>]*>/ /g' | tr -s ' \n' | head -60
  curl -sL https://api.github.com/repos/Makehuman-2/MH2_Asset_Repository_CCO/releases | python -c "
import json,sys
for r in json.load(sys.stdin)[:3]:
    print(r['tag_name'])
    for a in r['assets']: print('  ',a['name'],a['size'],a['browser_download_url'])"
  curl -sL https://api.github.com/repos/Makehuman-2/MH2_Asset_Repository_CCO/contents | python -c "
import json,sys;[print(x['name']) for x in json.load(sys.stdin)]"
  grep -rn "makehuman_system_assets" $M/src/mpfb --include=*.py | head -20
  exit 0
fi
