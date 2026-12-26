#!/bin/sh
# Takes our notes out of the code that a website hands to visitors, and packs it tighter. The repository keeps the readable files.
# Use: sh apps/slim/slim.sh <folder with the site>, as the last step before publishing. Only the .js files at the top of that folder.
# Names used from one file in another are kept, so the page works as before. If one file can't be packed, nothing is published.
set -eu
site=$(cd "$1" && pwd)
tool=$(mktemp -d)
npm install --silent --no-audit --no-fund --prefix "$tool" esbuild@0.28.2
for f in "$site"/*.js; do
  "$tool/node_modules/.bin/esbuild" "$f" --minify --charset=utf8 --legal-comments=inline --allow-overwrite --outfile="$f" --log-level=error \
    '--banner:js=/*! (c) 2026 Pinakl Digital Labs. All rights reserved. https://pinakl.in */'
done
rm -rf "$tool"
echo "$(ls "$site"/*.js | wc -l) files packed"
