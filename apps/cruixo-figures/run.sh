#!/bin/bash
cd "$(dirname "$0")"
mkdir -p out work
if [ "$1" = explore ]; then
  git clone -q --depth 1 https://github.com/makehumancommunity/mpfb2 work/mpfb2
  M=work/mpfb2
  find $M/src/mpfb/data -maxdepth 2 | head -80
  grep -rhoi "https\?://[^ )\"']*\(asset\|zip\)[^ )\"']*" $M/docs $M/README.md $M/src/mpfb --include=*.md --include=*.py --include=*.json | sort -u | head -30
  for f in 01_create_a_basic_human 05_setting_skin 06_adding_basic_assets 03_adding_a_default_rig 07_listing_asset_packs 08_listing_installed_clothes; do echo "=== $f"; cat $M/script_samples/$f.py; done
  echo "=== test_headless"; head -60 $M/test/test_headless.py
  echo "=== humanservice sigs"; grep -n "    def " $M/src/mpfb/services/humanservice.py
  echo "=== rigservice sigs"; grep -n "    def " $M/src/mpfb/services/rigservice.py
  echo "=== assetservice sigs"; grep -n "    def " $M/src/mpfb/services/assetservice.py
  echo "=== LICENSE.ASSETS"; cat $M/LICENSE.ASSETS.md | head -60
  exit 0
fi
