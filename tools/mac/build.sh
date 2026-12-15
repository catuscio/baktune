#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
test "$(uname -m)" = arm64
out="$(mktemp -d "$PWD/../BakTune-build.XXXXXXXX")"
app="$out/BakTune.app"
res="$app/Contents/Resources"
uvroot="${UV_ROOT:-/opt/homebrew/opt/uv}"
lipo "$uvroot/bin/uv" -verify_arch arm64
export RUSTFLAGS="${RUSTFLAGS:-} --remap-path-prefix=$HOME=/build"
desktop/build.sh
mkdir -p "$res/UI" "$app/Contents/MacOS"
cp desktop/src-tauri/target/release/baktune-desktop "$app/Contents/MacOS/Player"
codesign --force --sign - "$app/Contents/MacOS/Player"
(cd desktop && node_modules/.bin/vite build --config vite.connect.mjs --outDir "$res/UI" --emptyOutDir >&2)
cp desktop/connect.html "$res/UI/"
xcrun swiftc -parse-as-library -Osize -target arm64-apple-macos13 tools/mac/Connect.swift tools/mac/UpdateCheck.swift tools/mac/Language.swift -o "$app/Contents/MacOS/BakTune"
plutil -create xml1 "$app/Contents/Info.plist"
plutil -insert CFBundlePackageType -string APPL "$app/Contents/Info.plist"
plutil -insert CFBundleExecutable -string BakTune "$app/Contents/Info.plist"
plutil -insert LSMinimumSystemVersion -string 13.0 "$app/Contents/Info.plist"
info="$app/Contents/Info.plist"
plutil -replace CFBundleName -string 'BakTune' "$info"
plutil -insert CFBundleIdentifier -string com.catuscio.baktune "$info"
plutil -insert CFBundleVersion -string 1 "$info"
plutil -insert CFBundleShortVersionString -string 0.1.0 "$info"
plutil -insert BakTunePreview -bool true "$info"
mkdir -p "$res/source"
cp assets/brand/app-light.icns "$res/AppIcon.icns"
plutil -replace CFBundleIconFile -string AppIcon "$info"
cp "$uvroot"/{bin/uv,LICENSE-MIT,LICENSE-APACHE} tools/mac/setup.sh "$res/"
git ls-files -z -- .python-version README.md README.ko.md SKILL.md pyproject.toml requirements.txt uv.lock scripts assets references docs agents skills tools relay | tar --null -T - -cf - | tar -xf - -C "$res/source"
test -f "$res/source/relay/device.py"
for script in desktop_worker projects project_link song_review agent_player track_index mcp_server ui_language platform_io group_edits string_sessions; do
  test -f "$res/source/scripts/$script.py" || { echo "Stage scripts/$script.py before packaging" >&2; exit 1; }
done
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
echo "$out"
