#!/bin/bash
# Keep private keys outside the checkout and sign only a locally verified build.
set -euo pipefail
out=$(cd "${1:?Expected the verified preview directory}" && pwd)
key=${BAKTUNE_UPDATE_KEY:?Set the path to your private Ed25519 signing key}
unset BAKTUNE_UPDATE_KEY
cd "$(dirname "$0")/../.."
test -z "$(git status --porcelain)"
test -f "$key" && test ! -L "$key" && test "$(stat -f %Lp "$key")" = 600
.venv/bin/python tools/mac/verify_preview.py "$out"
zip="$out/BakTune-preview-arm64.zip"
test ! -e "$zip.sig"
temp=$(mktemp "$out/.signature.XXXXXX")
trap 'rm -f -- "$temp"' EXIT
openssl pkeyutl -sign -inkey "$key" -rawin -in "$zip" -out "$temp"
desktop/updater/target/release/baktune-update --verify "$zip" "$temp"
mv "$temp" "$zip.sig"
echo "$zip.sig"
