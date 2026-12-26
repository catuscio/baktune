#!/bin/bash
# Local ad hoc packaging only. Never submit, notarize or publish.
set -euo pipefail
if [[ $# -gt 1 ]]; then
  echo "Usage: tools/mac/free-preview.sh [path/to/stamped/BakTune.app]" >&2
  exit 2
fi
unset CDPATH
if [[ $# -eq 1 ]]; then app=$(cd -P "$1" && pwd -P); fi
cd -P "$(dirname "$0")/../.."
source tools/mac/stage.sh
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)" || { echo "Build from a clean checkout." >&2; exit 1; }
sha=$(git rev-parse HEAD)
cleanup_preview() {
  if [[ -n ${build_id:-} ]]; then discard_mac_stage "$build_dir" "$build_id"; fi
  if [[ -n ${release_id:-} ]]; then discard_mac_stage "$out" "$release_id"; fi
}
build_id=
release_id=
trap cleanup_preview EXIT
if [[ $# -eq 0 ]]; then
  app=$(tools/mac/prepare-beta.sh | tail -1)
  build_dir=${app%/*}
  [[ $app == "$build_dir/BakTune.app" &&
     ${build_dir%/*} == "$PWD/artifacts/mac.noindex" &&
     ${build_dir##*/} == BakTune-build.???????? ]]
  build_id=$(mac_stage_id "$build_dir")
fi
test "$(plutil -extract BakTuneSourceCommit raw "$app/Contents/Info.plist")" = "$sha" || {
  echo "Rebuild the preview from this exact commit." >&2; exit 1;
}
out=$(tools/mac/release.sh "$app" | tail -1)
[[ ${out%/*} == "$PWD/artifacts/mac.noindex" && ${out##*/} == BakTune-release.???????? ]]
release_id=$(mac_stage_id "$out")
copy_id=$(mac_stage_id "$out/BakTune")
test "$sha" = "$(git rev-parse HEAD)"
test -z "$(git status --porcelain)"
.venv/bin/python tools/mac/verify_preview.py "$out"
discard_mac_stage "$out/BakTune" "$copy_id"
release_id=
echo "$out"
