#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
test "$(uname -m)" = arm64
out="$(mktemp -d "$PWD/../BakTune-build.XXXXXXXX")"
app="$out/BakTune.app"
res="$app/Contents/Resources"
uvroot="${UV_ROOT:-/opt/homebrew/opt/uv}"
lipo "$uvroot/bin/uv" -verify_arch arm64
if command -v node >/dev/null && [[ -x desktop/node_modules/.bin/vite && "${BAKTUNE_APPLESCRIPT:-0}" != 1 ]]; then
  mkdir -p "$res/UI" "$app/Contents/MacOS"
  (cd desktop && node_modules/.bin/vite build --config vite.connect.mjs --outDir "$res/UI" --emptyOutDir >&2)
  cp desktop/connect.html "$res/UI/"
  xcrun swiftc -parse-as-library -Osize -target arm64-apple-macos13 tools/mac/Connect.swift tools/mac/UpdateCheck.swift tools/mac/Language.swift -o "$app/Contents/MacOS/Connect"
  plutil -create xml1 "$app/Contents/Info.plist"
  plutil -insert CFBundlePackageType -string APPL "$app/Contents/Info.plist"
  plutil -insert CFBundleExecutable -string Connect "$app/Contents/Info.plist"
  plutil -insert LSMinimumSystemVersion -string 13.0 "$app/Contents/Info.plist"
else
  osacompile -o "$app" tools/mac/setup.applescript
fi
info="$app/Contents/Info.plist"
plutil -replace CFBundleName -string 'BakTune Connect' "$info"
plutil -insert CFBundleIdentifier -string com.catuscio.baktune.connect "$info"
plutil -insert CFBundleVersion -string 1 "$info"
plutil -insert CFBundleShortVersionString -string 0.1.0 "$info"
plutil -insert BakTunePreview -bool true "$info"
mkdir -p "$res/source"
cp assets/brand/app-light.icns "$res/AppIcon.icns"
plutil -replace CFBundleIconFile -string AppIcon "$info"
cp "$uvroot"/{bin/uv,LICENSE-MIT,LICENSE-APACHE} tools/mac/setup.sh "$res/"
git ls-files -z -- .python-version README.md README.ko.md SKILL.md pyproject.toml requirements.txt uv.lock scripts assets references docs agents skills tools | tar --null -T - -cf - | tar -xf - -C "$res/source"
for script in desktop_worker projects project_link song_review mcp_server ui_language platform_io group_edits string_sessions; do
  test -f "$res/source/scripts/$script.py" || { echo "Stage scripts/$script.py before packaging" >&2; exit 1; }
done
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
cd "$out"
ditto -c -k --keepParent BakTune.app BakTune-Connect-preview-arm64.zip
shasum -a 256 BakTune-Connect-preview-arm64.zip > SHA256SUMS
echo "$out"
