#!/bin/bash
cd "$(dirname "$0")"
mkdir -p out work
if [ "$1" = explore ]; then
  git clone -q --depth 1 https://github.com/makehumancommunity/mpfb2 work/mpfb2
  curl -sL -o work/sys.zip https://github.com/Makehuman-2/MH2_Asset_Repository_CCO/releases/download/CC0/hm08-mh_system_CC0.zip
  ls -la work/sys.zip
  unzip -q work/sys.zip -d work/sysassets
  find work/sysassets -maxdepth 3 | head -60
  find work/sysassets -iname "*sport*" -o -iname "*shorts*" -o -iname "*tshirt*" -o -iname "*track*" -o -iname "*pants*" -o -iname "shoes0*.mhclo" -o -iname "*.mhclo" | head -80
  python probe.py 2>&1 | tail -40
  exit 0
fi
