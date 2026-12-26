#!/bin/bash
# Build and stamp locally. Signing and submission require the separate release step.
set -euo pipefail
unset CDPATH
cd -P "$(dirname "$0")/../.."
source tools/mac/stage.sh
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)"
sha=$(git rev-parse HEAD)
app=$(desktop/package-mac.sh | tail -1)
build_dir=${app%/*}
[[ $app == "$build_dir/BakTune.app" &&
   ${build_dir%/*} == "$PWD/artifacts/mac.noindex" &&
   ${build_dir##*/} == BakTune-build.???????? ]]
build_id=$(mac_stage_id "$build_dir")
trap 'discard_mac_stage "$build_dir" "$build_id"' EXIT
test "$(git rev-parse HEAD)" = "$sha"
test -z "$(git status --porcelain)"
plutil -insert BakTuneSourceCommit -string "$sha" "$app/Contents/Info.plist"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
echo "$app"
trap - EXIT
