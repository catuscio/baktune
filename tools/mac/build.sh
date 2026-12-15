#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
test "$(uname -m)" = arm64
out="$(mktemp -d "$PWD/../BakTune-build.XXXXXXXX")"
app="$out/BakTune.app"
res="$app/Contents/Resources"
uvroot="${UV_ROOT:-/opt/homebrew/opt/uv}"
osacompile -o "$app" tools/mac/setup.applescript
info="$app/Contents/Info.plist"
plutil -replace CFBundleName -string 'BakTune Connect' "$info"
plutil -insert CFBundleIdentifier -string com.catuscio.baktune.connect "$info"
plutil -insert CFBundleVersion -string 1 "$info"
plutil -insert CFBundleShortVersionString -string 0.1.0 "$info"
mkdir -p "$res/source"
cp "$uvroot"/{bin/uv,LICENSE-MIT,LICENSE-APACHE} tools/mac/setup.sh "$res/"
git ls-files -z -- .python-version README.md README.ko.md SKILL.md pyproject.toml requirements.txt uv.lock scripts assets references docs agents skills tools | tar --null -T - -cf - | tar -xf - -C "$res/source"
for script in desktop_worker projects project_link song_review mcp_server; do
  test -f "$res/source/scripts/$script.py" || { echo "Stage scripts/$script.py before packaging" >&2; exit 1; }
done
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
cd "$out"
ditto -c -k --keepParent BakTune.app BakTune-arm64.zip
shasum -a 256 BakTune-arm64.zip > SHA256SUMS
echo "$out"
