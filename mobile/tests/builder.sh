#!/bin/bash
set -euo pipefail
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
swiftc -O -g -D BUILDER_TESTS mobile/core/{BlockCompiler,Ports,SwitchProfiles,NativePackage,ProjectStore}.swift mobile/tests/ProfileTests.swift -o "$dir/tests"
"$dir/tests" upstream-games/compatibility.json "$dir" "$@"
cat >> "$dir/entry.cpp" <<'CPP'

int main() {
    uint64_t regs[32] = {};
    if (nx_entry(regs,0,1) != 3) return 1;
    return nx_entry(regs,0,3) || regs[0] != 43;
}
CPP
c++ -std=c++17 -Werror -Wall -Wextra "$dir/entry.cpp" -o "$dir/entry"
"$dir/entry"
python3 - "$dir" <<'PY'
from pathlib import Path
import sys, zipfile
base = Path(sys.argv[1])
with zipfile.ZipFile(base/'Test.ipa') as z:
    assert not z.testzip() and len(z.namelist()) == 3
    for name in z.namelist():
        assert name.startswith('Payload/Test.app/')
        assert z.read(name) == (base/'Fixture.xcarchive/Products/Applications'/name[8:]).read_bytes()
    assert z.getinfo('Payload/Test.app/Test').external_attr >> 16 == 0o100755
print('Compiled A64 result and independent archive checks passed')
PY
if [[ -n "${1:-}" ]]; then
    unzip -q "$dir/real.ipa" -d "$dir/output"
    diff -r "$1" "$dir/output/Payload/NXFusion.app"
    codesign --verify --strict "$dir/output/Payload/NXFusion.app"
fi
if [[ -n "${1:-}" ]]; then
python3 - "$dir" "$1" <<'PY'
import pathlib, sys, zipfile, plistlib
root, app = map(pathlib.Path,sys.argv[1:])
games = list(root.glob('*.ipa'))
assert len(games) == 7
for path in games:
    if path.stem in ('Test','real'): continue
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        prefix, = [n[:-10] for n in z.namelist() if n.endswith('/Info.plist')]
        info = plistlib.loads(z.read(prefix+'Info.plist'))
        assert info['NXFusionLaunchID'] == path.stem
        assert info['CFBundleIdentifier'] == 'org.nxfusion.game.'+path.stem
        assert z.read(prefix+'NXFusion') == (app/'NXFusion').read_bytes()
        assert not any('_CodeSignature' in n or 'mobileprovision' in n for n in z.namelist())
print('Verified all five single-game IPA exports')
PY
fi
python3 -c 'from fusioncore.mobile_core import arcade_source; print(arcade_source())' > "$dir/moves.cpp"
c++ -std=c++17 -O2 -c "$dir/moves.cpp" -o "$dir/moves.o"
swiftc -O -import-objc-header mobile/NXFusionCore.h mobile/FusionArcade.swift mobile/FusionCatalog.swift mobile/tests/Arcade.swift "$dir/moves.o" -lc++ -o "$dir/games"
"$dir/games" upstream-games/catalog.json

# Publish the exact player exports from the device-package test, with fresh
# ad hoc signatures, only in the packaging job's existing output directory.
if [[ -n "${RUNNER_TEMP:-}" && "${1:-}" == "$RUNNER_TEMP/unpacked/Payload/NXFusion.app" && -f "$RUNNER_TEMP/packages/NXFusion-Mobile.ipa" ]]; then
    for game in glow-grid tile-drift echo-pairs circuit-walk orbit-shift; do
        target="$dir/$game"
        unzip -q "$dir/$game.ipa" -d "$target"
        mv "$target"/Payload/*.app "$target/Payload/NXFusion.app"
        (
            cd "$target"
            codesign --force --sign - --timestamp=none Payload/NXFusion.app
            codesign --verify --strict Payload/NXFusion.app
            zip -qr "$RUNNER_TEMP/packages/$game.ipa" Payload
        )
        (
            cd "$RUNNER_TEMP/packages"
            unzip -tq "$game.ipa"
            shasum -a 256 "$game.ipa" > "$game.ipa.sha256"
        )
    done
fi
