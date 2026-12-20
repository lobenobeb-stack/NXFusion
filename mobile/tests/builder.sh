#!/bin/bash
set -euo pipefail
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
swiftc -O -g -D BUILDER_TESTS mobile/core/{BlockCompiler,SwitchProfiles,NativePackage,ProjectStore}.swift mobile/tests/ProfileTests.swift -o "$dir/tests"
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
