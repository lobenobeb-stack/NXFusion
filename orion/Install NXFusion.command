#!/bin/bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
  printf '%s\n' 'Native Mac builds require an Apple Silicon Mac running macOS.' >&2
  exit 1
fi
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3.12 >/dev/null; then
  printf '%s\n' 'Install native ARM64 Python 3.12 from python.org, then reopen this installer.' >&2
  exit 1
fi
if ! git --version >/dev/null 2>&1; then
  printf '%s\n' 'Install Apple Command Line Tools (xcode-select --install), then reopen.' >&2
  exit 1
fi
if ! xcodebuild -version >/dev/null 2>&1; then
  printf '%s\n' 'Full Xcode is needed to build games. Select the upstream-compatible version in Settings after launch.'
fi
python3.12 install_nxfusion.py
