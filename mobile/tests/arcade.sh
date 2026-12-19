#!/usr/bin/env bash
# Run the same A64 translation units and Swift models that XcodeGen will compile.
set -euo pipefail
repo="$(cd "$(dirname "$0")/../.." && pwd)"
source_tree="${1:?Pass the prepared mobile checkout}"
app="$source_tree/ios-app/HyperCore"
core="$app/NXFusionCore"
out="${2:?Pass a temporary test directory}"
mkdir -p "$out"
c++ -std=c++17 -O2 -c "$core/NXFusionArcade.cpp" -o "$out/arcade.o"
swiftc -O -import-objc-header "$core/NXFusionCore.h" \
    "$app/Library/FusionArcade.swift" "$app/Library/FusionCatalog.swift" \
    "$repo/mobile/tests/Arcade.swift" "$out/arcade.o" -o "$out/arcade-tests"
"$out/arcade-tests" "$repo/upstream-games/catalog.json"
python3 "$repo/mobile/tests/bench_shelf.py" "$source_tree"
