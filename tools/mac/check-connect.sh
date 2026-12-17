#!/bin/bash
# Check the actual package and run the UI-only probe in a separate build.
set -euo pipefail
app=$(cd "${1:?Pass the local BakTune.app}" && pwd)
cd "$(dirname "$0")/../.."
cmp assets/brand/app-light.icns "$app/Contents/Resources/AppIcon.icns"
test "$(plutil -extract CFBundleIconFile raw "$app/Contents/Info.plist")" = AppIcon
test "$(plutil -extract BakTuneSourceCommit raw "$app/Contents/Info.plist")" = "$(git rev-parse HEAD)"
test ! -e "$app/Contents/MacOS/Player"
test ! -d "$app/Contents/Resources/UI"
codesign --verify --deep --strict "$app"
# The public build must not honor developer CLI switches.
if "$app/Contents/MacOS/BakTune" --setup-probe; then exit 1; fi
case "${2:-}" in
  "") desktop/build.sh --features probe
      binary=desktop/src-tauri/target/release/baktune-desktop ;;
  --intel) desktop/build.sh --features probe --target x86_64-apple-darwin
      binary=desktop/src-tauri/target/x86_64-apple-darwin/release/baktune-desktop ;;
  *) echo "Usage: $0 /path/to/BakTune.app [--intel]" >&2; exit 2 ;;
esac
desktop/check-setup.sh "$binary"
