#!/bin/bash
set -euo pipefail
fail() {
  /usr/bin/osascript -e 'on run argv' -e 'display alert "NXFusion Orion" message (item 1 of argv) as critical' -e 'end run' "$1" || true
  exit 1
}
[[ "$(/usr/bin/uname -m)" == arm64 ]] || fail 'This edition needs an Apple Silicon Mac running natively.'
resources="$(cd -- "$(dirname -- "$0")/../Resources/payload" && pwd)"
dest="$HOME/Library/Application Support/NXFusion/Orion-0.37.3"
/bin/mkdir -p "$dest" || fail 'Could not create the NXFusion user folder.'
for name in 'install_nxfusion.py' 'orion_layout.py' 'nxfusion.png' 'nxfusion.ico' 'UPSTREAM-LICENSE.txt' 'README.txt' 'Install NXFusion.command' 'Launch NXFusion.command'; do
  /bin/cp -f "$resources/$name" "$dest/$name" || fail 'Could not install the NXFusion source files.'
done
/bin/chmod +x "$dest/Install NXFusion.command" "$dest/Launch NXFusion.command"
/usr/bin/open -a Terminal "$dest/Install NXFusion.command" || fail 'Could not open the setup in Terminal.'
