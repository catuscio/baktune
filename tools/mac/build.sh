#!/bin/bash
set -euo pipefail
unset CDPATH
cd -P "$(dirname "$0")/../.."
test "$(uname -m)" = arm64
source tools/mac/stage.sh
stage_mac_output build
app="$out/BakTune.app"
res="$app/Contents/Resources"
export RUSTFLAGS="${RUSTFLAGS:-} --remap-path-prefix=$HOME=/build"
desktop/build.sh
PATH="$HOME/.cargo/bin:$PATH" cargo build --manifest-path desktop/updater/Cargo.toml --release --locked
mkdir -p "$res" "$app/Contents/MacOS"
# Tauri embeds the two Vite entry points. Only a paired launch gets player IPC.
test -s desktop/dist/index.html && test -s desktop/dist/connect.html
cp desktop/src-tauri/target/release/baktune-desktop "$app/Contents/MacOS/BakTune"
cp desktop/updater/target/release/baktune-update "$app/Contents/MacOS/BakTuneUpdate"
codesign --force --sign - "$app/Contents/MacOS/BakTuneUpdate"
plutil -create xml1 "$app/Contents/Info.plist"
plutil -insert CFBundlePackageType -string APPL "$app/Contents/Info.plist"
plutil -insert CFBundleExecutable -string BakTune "$app/Contents/Info.plist"
plutil -insert LSMinimumSystemVersion -string 13.0 "$app/Contents/Info.plist"
info="$app/Contents/Info.plist"
plutil -replace CFBundleName -string 'BakTune' "$info"
plutil -insert CFBundleIdentifier -string com.catuscio.baktune "$info"
plutil -insert CFBundleVersion -string 15 "$info"
plutil -insert CFBundleShortVersionString -string 0.1.0 "$info"
plutil -insert BakTunePreview -bool true "$info"
mkdir -p "$res/source"
cp assets/brand/yuja.icns "$res/AppIcon.icns"
plutil -replace CFBundleIconFile -string AppIcon "$info"
cp tools/mac/setup.sh "$res/"
.venv/bin/python -EsB tools/mac/embedded_runtime.py "$res/runtime"
.venv/bin/python -EsB tools/mac/notices.py "$res"
# The Finder icon already lives at Resources/AppIcon.icns.
git ls-files -z -- .python-version LICENSE README.md README.ko.md SKILL.md pyproject.toml requirements.txt uv.lock scripts assets references docs agents skills tools ':(exclude)assets/brand/yuja.icns' | tar --null -T - -cf - | tar -xf - -C "$res/source"
test ! -e "$res/source/relay"
for file in references/controls{,.ko}.md assets/brand/octicons-LICENSE.txt; do
  test -s "$res/source/$file" || { echo "Stage $file before packaging" >&2; exit 1; }
done
for script in model_packs model_inference models/registry models/runtime models/beat_this models/basic_pitch models/bass_pitch models/drum_bleed core/pulse core/bass_contact core/mic_balance desktop_worker projects project_link song_review agent_player agent_session connection session_setup session_guidance tempo_estimate live_review track_index mcp_server ui_language platform_io group_edits string_sessions; do
  test -f "$res/source/scripts/$script.py" || { echo "Stage scripts/$script.py before packaging" >&2; exit 1; }
done
.venv/bin/python -EsB tools/mac/pack_policy.py "$res"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
echo "$out"
trap - EXIT
