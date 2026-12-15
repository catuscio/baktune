#!/bin/bash
# Local preview only. Never distribute this ad hoc build as an Apple release.
set -euo pipefail
cd "$(dirname "$0")"
# Keep local account paths out of Rust diagnostics in packaged binaries.
export RUSTFLAGS="${RUSTFLAGS:-} --remap-path-prefix=$HOME=/build"
./build.sh
out=$(mktemp -d "$PWD/../desktop-preview.XXXXXXXX")
app="$out/BakTune.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources"
cp src-tauri/target/release/baktune-desktop "$app/Contents/MacOS/BakTune"
# Ship the matching engine source, never a local project or interpreter.
(cd .. && git ls-files -z scripts assets | tar --null -T - -cf -) | tar -xf - -C "$app/Contents/Resources"
cp ../assets/brand/app-light.icns "$app/Contents/Resources/AppIcon.icns"
cat >"$app/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<plist version="1.0"><dict>
<key>CFBundleName</key><string>BakTune</string>
<key>CFBundleIdentifier</key><string>com.catuscio.baktune</string>
<key>CFBundleExecutable</key><string>BakTune</string>
<key>CFBundleIconFile</key><string>AppIcon</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>0.1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
plutil -lint "$app/Contents/Info.plist"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
echo "$app"
