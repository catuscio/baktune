#!/bin/bash
# Local ad hoc packaging only. Never submit, notarize or publish.
set -euo pipefail
if [[ $# -gt 1 ]]; then
  echo "Usage: tools/mac/free-preview.sh [path/to/stamped/BakTune.app]" >&2
  exit 2
fi
if [[ $# -eq 1 ]]; then app=$(cd "$1" && pwd); fi
cd "$(dirname "$0")/../.."
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)" || { echo "Build from a clean checkout." >&2; exit 1; }
sha=$(git rev-parse HEAD)
if [[ $# -eq 0 ]]; then app=$(tools/mac/prepare-beta.sh | tail -1); fi
test "$(plutil -extract BakTuneSourceCommit raw "$app/Contents/Info.plist")" = "$sha" || {
  echo "Rebuild the preview from this exact commit." >&2; exit 1;
}
out=$(tools/mac/release.sh "$app" | tail -1)
test "$sha" = "$(git rev-parse HEAD)"
test -z "$(git status --porcelain)"
.venv/bin/python tools/mac/verify_preview.py "$out"
echo "$out"
