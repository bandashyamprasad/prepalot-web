#!/bin/bash
# Cruixo stretch figures: fetch MPFB2 (code) + MakeHuman system assets (CC0 clothes), then render with Blender (bpy).
cd "$(dirname "$0")"
mkdir -p out work
git clone -q --depth 1 https://github.com/makehumancommunity/mpfb2 work/mpfb2
git -C work/mpfb2 log -1 --format='mpfb2 commit %H %cd'
curl -sL --retry 3 -o work/sys.zip https://github.com/Makehuman-2/MH2_Asset_Repository_CCO/releases/download/CC0/hm08-mh_system_CC0.zip
ls -la work/sys.zip
mkdir -p work/mpfbhome/data
unzip -q -o work/sys.zip 'assets/clothes/*' -d work/sysassets
mv work/sysassets/assets/clothes work/mpfbhome/data/clothes
rm -f work/sys.zip
python -u render.py "$1" 2>&1 | grep -v "^$" | tail -n 600
exit ${PIPESTATUS[0]}
