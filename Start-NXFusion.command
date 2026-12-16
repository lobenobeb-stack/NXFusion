#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then echo 'NXFusion Mac Studio requires Apple Silicon macOS.'; exit 1; fi
for candidate in /opt/homebrew/opt/python@3.12/bin/python3.12 /opt/homebrew/bin/python3.12 /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 /usr/local/bin/python3.12 python3.12; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -I -c 'import tkinter, sys, platform; assert sys.version_info[:2] == (3,12) and platform.machine() == "arm64"' >/dev/null 2>&1; then
    exec "$candidate" -I bootstrap.py --window
  fi
done
printf '%s\n' 'Install Python 3.12 with Tcl/Tk from python.org, or use Homebrew python@3.12 and python-tk@3.12. Then reopen this file.'
read -r -p 'Press Enter to close.' _
exit 1
