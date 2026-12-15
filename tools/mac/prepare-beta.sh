#!/bin/bash
# Build and stamp locally. Signing and submission require the separate release step.
set -euo pipefail
cd "$(dirname "$0")/../.."
test "$(git branch --show-current)" = main
test -z "$(git status --porcelain)"
sha=$(git rev-parse HEAD)
app=$(desktop/package-mac.sh | tail -1)
test "$(git rev-parse HEAD)" = "$sha"
test -z "$(git status --porcelain)"
plutil -insert BakTuneSourceCommit -string "$sha" "$app/Contents/Info.plist"
codesign --force --sign - "$app"
codesign --verify --strict --deep "$app"
echo "$app"
