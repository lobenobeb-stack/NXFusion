#!/usr/bin/env bash
# One build path for a local Apple Silicon Mac and the GitHub Xcode 27 runner.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo"
out="${1:?Usage: bash mobile/build-device.sh NEW_OUTPUT_DIRECTORY [release|archive]}"
case "$out" in /*) ;; *) out="$repo/$out" ;; esac
if [[ -e "$out" ]]; then echo "Choose a new output directory: $out" >&2; exit 2; fi
mode="${2:-release}"
case "$mode" in release|archive) ;; *) echo "Unknown engine input" >&2; exit 2;; esac
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
    echo 'Building the IPA requires an Apple Silicon Mac with Xcode 27.' >&2
    exit 2
fi
if [[ -z "${DEVELOPER_DIR:-}" ]]; then
    xc="$(find /Applications -maxdepth 1 -name 'Xcode_27*.app' | grep -E '/Xcode_27([.][0-9]+)*[.]app$' | sort -V | tail -1 || true)"
    if [[ -n "$xc" ]]; then export DEVELOPER_DIR="$xc/Contents/Developer"; fi
fi
xcodebuild -version
xcodebuild -version | grep -E '^Xcode 27([.]|$)'
xcrun --sdk iphoneos --show-sdk-version
for tool in xcodegen ldid cargo cmake; do command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 2; }; done
python3 -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11 or newer required"'
work="$(mktemp -d "${RUNNER_TEMP:-${TMPDIR:-/tmp}}/nxfusion.XXXXXXXX")"
echo "Build directory: $work"
export IBUILDER_ENGINE_NEXT=1
export IBUILDER_ENGINE_NEXT_DM="$work/source/target/engine-inputs/engine"
version="$(python3 -c 'import json; print(json.load(open("mobile/pins.json"))["mobile_version"])')"
python3 -m unittest discover -s mobile/tests -v
python3 mobile/prepare.py "$work/source"
cd "$work/source"
lib=ios-app/HyperCore/Library
xcrun swiftc "$lib/FusionProfiles.swift" "$repo/mobile/tests/ProfileFilters.swift" -o "$work/profile-tests"
"$work/profile-tests"
xcrun swiftc "$lib/TouchLayoutLogic.swift" "$lib/NXFusionTouchPresets.swift" "$repo/mobile/tests/TouchPresets.swift" -o "$work/touch-tests"
"$work/touch-tests"
if [[ "$mode" == archive ]]; then
    scripts/fetch-engine-inputs.sh
else
    python3 "$repo/mobile/engine_inputs.py" "$PWD"
fi
python3 "$repo/mobile/validate_catalog.py" "$PWD" --rust
cargo test --locked -p ibuilder-pipeline --lib lan_play_row_maps_to_the_engine_network_switch_both_ways
scripts/fetch-deps.sh device --app-only
scripts/package-ipa.sh device
src="$(find dist -maxdepth 1 -type f -name 'iBuilderNX-[0-9]*.ipa' | sort | tail -1)"
test -n "$src"
scripts/verify-ipa.sh "$src" device
unzip -q "$src" -d "$work/check"
app=("$work/check"/Payload/*.app)
test "${#app[@]}" -eq 1
python3 "$repo/mobile/verify_identity.py" "${app[0]}"
python3 "$repo/mobile/validate_catalog.py" "${app[0]}" --out "$work/engine-audit.json"
scripts/check-no-spawn.sh "${app[0]}"
mkdir "$out"
cp "$src" "$out/NXFusion-Mobile-$version.ipa"
cp LICENSE "$out/iBuilder-LICENSE.txt"
cp NOTICE.md "$out/iBuilder-NOTICE.md"
cp "$repo/mobile/profiles/nxnative-LICENSE.txt" "$work/engine-audit.json" "$out/"
cd "$out"
shasum -a 256 "NXFusion-Mobile-$version.ipa" > "NXFusion-Mobile-$version.ipa.sha256"
echo "Verified IPA: $out/NXFusion-Mobile-$version.ipa"
