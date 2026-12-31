#!/usr/bin/env bash
set -euo pipefail
d=_private/spatial/group
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for tool in flat flat_check unique prefix; do
  g++ -O3 -std=c++17 "long_$tool.cpp" -o "$tmp/$tool"
done
"$tmp/flat" "$tmp/a.aig" < "$d/16384.net" 2>"$tmp/stats"
cat "$tmp/stats"
"$tmp/flat_check" "$d/16384.net" "$tmp/a.aig" "$(sed -E 's/.* global=([0-9]+) .*/\1/' "$tmp/stats")"
for mode in intern check; do
  "$tmp/unique" "$tmp/a.aig" "$tmp/b.aig" "$tmp/map" "$mode"
done
"$tmp/prefix" "$tmp/b.aig" _private/spatial/prefix/64.aig "$d/16384.aig"
sha256sum "$d/16384.net" _private/spatial/prefix/64.aig "$d/16384.aig"
