#!/bin/bash
# Refresh the offline renderer from a trusted Lite Orb checkout after npm ci.
# Run desktop/update-lite-orb.sh [--check] [path/to/lite-orb] from BakTune.
set -euo pipefail
unset CDPATH
here=$(cd -P "$(dirname "$0")" && pwd)
check=false
if [[ ${1:-} == --check ]]; then check=true; shift; fi
[[ $# -le 1 ]] || exit 2
repo=$(cd -P "${1:-$here/../../lite-orb}" && pwd)
dest="$here/src/lite-orb"
if [[ $(git -C "$repo" rev-parse --show-toplevel) != "$repo" ||
      -n $(git -C "$repo" status --porcelain) ]]; then
  echo "Expected a clean Lite Orb checkout." >&2
  exit 1
fi
sha=$(git -C "$repo" rev-parse HEAD)
node -e '
const {readFileSync} = require("node:fs");
if (JSON.parse(readFileSync(process.argv[1])).name !== "@catuscio/lite-orb")
  throw new Error("Expected @catuscio/lite-orb");
' "$repo/package.json"

# Regenerate ignored dist files so REVISION always identifies their source.
npm --prefix "$repo" run build
stage=$(mktemp -d "${TMPDIR:-/tmp}/lite-orb.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
cp "$repo"/dist/{orb,palettes,quality,shaders}.{js,d.ts} "$repo/LICENSE" "$stage/"
printf '%s\n' "$sha" > "$stage/REVISION"
if [[ $(git -C "$repo" rev-parse HEAD) != "$sha" ||
      -n $(git -C "$repo" status --porcelain) ]]; then
  echo "Lite Orb changed during compilation." >&2
  exit 1
fi
if ! "$check"; then
  [[ ! -L "$dest" ]]
  mkdir -p "$dest"
  for file in "$stage"/*; do
    [[ ! -L "$dest/${file##*/}" ]]
  done
  cp "$stage"/* "$dest/"
fi
diff -qr "$stage" "$dest"
echo "Lite Orb $sha"
