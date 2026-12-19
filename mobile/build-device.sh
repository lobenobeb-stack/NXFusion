#!/usr/bin/env bash
# Both Mac architectures build the same arm64 iPhoneOS target.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo"
out="${1:?Usage: bash mobile/build-device.sh NEW_OUTPUT_DIRECTORY [release|archive]}"
case "$out" in /*) ;; *) out="$repo/$out" ;; esac
if [[ -e "$out" ]]; then echo "Choose a new output directory: $out" >&2; exit 2; fi
mode="${2:-release}"
case "$mode" in release|archive) ;; *) echo "Unknown engine input" >&2; exit 2;; esac
case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) xcode_version=27 ;;
    Darwin-x86_64) xcode_version=26.6 ;;
    *) echo 'Use macOS with Xcode 27 on Apple Silicon or Xcode 26.6 on Intel.' >&2; exit 2 ;;
esac
if [[ "$xcode_version" == 26.6 && -z "${DEVELOPER_DIR:-}" && -d /Applications/Xcode_26.6.app ]]; then
    export DEVELOPER_DIR=/Applications/Xcode_26.6.app/Contents/Developer
fi
if [[ "$xcode_version" == 27 && -z "${DEVELOPER_DIR:-}" ]]; then
    xc="$(find /Applications -maxdepth 1 -name 'Xcode_27*.app' | grep -E '/Xcode_27([.][0-9]+)*[.]app$' | sort -V | tail -1 || true)"
    if [[ -n "$xc" ]]; then export DEVELOPER_DIR="$xc/Contents/Developer"; fi
fi
xcodebuild -version
case "$(xcodebuild -version | head -1)" in
    "Xcode $xcode_version"|"Xcode $xcode_version".*) ;;
    *) echo "Expected Xcode $xcode_version" >&2; exit 2 ;;
esac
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
if [[ "$xcode_version" == 26.6 ]]; then
    # Bound SwiftUI type inference on the older compiler. Preserve modifier order.
    git apply --whitespace=error "$repo/mobile/xcode26.patch"
fi
bash "$repo/mobile/tests/arcade.sh" "$PWD" "$work/arcade"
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
