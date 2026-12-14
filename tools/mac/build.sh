#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.."
test "$(uname -m)" = arm64
out="$(mktemp -d "$PWD/../BakTune-build.XXXXXXXX")"
app="$out/BakTune.app"
res="$app/Contents/Resources"
uvroot="${UV_ROOT:-/opt/homebrew/opt/uv}"
osacompile -o "$app" tools/mac/setup.applescript
mkdir -p "$res/source"
cp "$uvroot"/{bin/uv,LICENSE-MIT,LICENSE-APACHE} tools/mac/setup.sh "$res/"
git ls-files -z -- .python-version README.md README.ko.md SKILL.md pyproject.toml requirements.txt uv.lock scripts assets references docs agents skills tools | tar --null -T - -cf - | tar -xf - -C "$res/source"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
cd "$out"
ditto -c -k --keepParent BakTune.app BakTune-arm64.zip
shasum -a 256 BakTune-arm64.zip > SHA256SUMS
echo "$out"
