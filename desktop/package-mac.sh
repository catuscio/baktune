#!/bin/bash
# Local preview only. Never distribute this ad hoc build as an Apple release.
set -euo pipefail
cd "$(dirname "$0")"
./build.sh
out=$(mktemp -d "$PWD/../desktop-preview.XXXXXXXX")
app="$out/BakTune.app"
mkdir -p "$app/Contents/MacOS" "$app/Contents/Resources" "$out/AppIcon.iconset"
cp src-tauri/target/release/baktune-desktop "$app/Contents/MacOS/BakTune"
# Ship the matching engine source, never a local project or interpreter.
(cd .. && git ls-files -z scripts assets | tar --null -T - -cf -) | tar -xf - -C "$app/Contents/Resources"
for size in 16 32 128 256 512; do
    for scale in 1 2; do
        suffix=''
        if [[ $scale == 2 ]]; then suffix='@2x'; fi
        sips -z "$((size*scale))" "$((size*scale))" src-tauri/icons/icon.png \
          --out "$out/AppIcon.iconset/icon_${size}x${size}${suffix}.png" >/dev/null
    done
done
iconutil -c icns "$out/AppIcon.iconset" -o "$app/Contents/Resources/AppIcon.icns"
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
