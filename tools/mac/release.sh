#!/bin/bash
# Package one agent plugin and its internal player. No Apple submission unless explicitly requested.
set -euo pipefail
if [[ $# -lt 1 || $# -gt 2 || ( $# == 2 && "$2" != --notarize ) ]]; then
  echo "Usage: tools/mac/release.sh /path/to/BakTune.app [--notarize]" >&2
  exit 2
fi
unset CDPATH
src="$(cd -P "$1" && pwd -P)"
test -x "$src/Contents/MacOS/BakTune"
codesign --verify --deep --strict "$src"
cd -P "$(dirname "$0")/../.."
if [[ $# == 2 ]]; then
  : "${BAKTUNE_SIGN_ID:?Developer ID Application identity required}"
  : "${BAKTUNE_NOTARY_PROFILE:?Keychain profile required}"
  [[ "$BAKTUNE_SIGN_ID" == "Developer ID Application: "* ]]
  security find-identity -v -p codesigning | grep -Fq "\"$BAKTUNE_SIGN_ID\""
  xcrun --find notarytool >/dev/null
fi
source tools/mac/stage.sh
stage_mac_output release
bundle="$out/BakTune"
app="$bundle/BakTune.app"
mkdir "$bundle"
ditto "$src" "$app"
test ! -e "$app/Contents/MacOS/Player"
test ! -e "$app/Contents/Resources/UI"
archive=BakTune-preview-arm64.zip
if [[ $# == 2 ]]; then
  runtime="$app/Contents/Resources/runtime"
  find "$runtime/lib" -type f \( -name '*.so' -o -name '*.dylib' \) -exec \
    codesign --force --options runtime --timestamp --sign "$BAKTUNE_SIGN_ID" {} +
  for binary in "$runtime/bin/python3" "$app/Contents/MacOS/BakTuneUpdate" "$app"; do
    codesign --force --options runtime --timestamp --sign "$BAKTUNE_SIGN_ID" "$binary"
  done
  ditto -c -k --keepParent "$bundle" "$out/submission.zip"
  xcrun notarytool submit "$out/submission.zip" --keychain-profile "$BAKTUNE_NOTARY_PROFILE" \
    --wait --output-format json > "$out/submission.json"
  test "$(plutil -extract status raw "$out/submission.json")" = Accepted
  for target in "$app"; do
    xcrun stapler staple "$target"
    xcrun stapler validate "$target"
    spctl --assess --type execute "$target"
  done
  archive=BakTune-arm64.zip
fi
for target in "$app"; do
  codesign --verify --deep --strict "$target"
done
cd "$out"
if [[ $# == 1 ]]; then
  # Keep Finder metadata and local extended attributes out of the preview.
  ditto --norsrc -c -k --keepParent BakTune "$archive"
else
  ditto -c -k --keepParent BakTune "$archive"
fi
# Preview 10 clients enforce this cap before extraction.
test "$(stat -f %z "$archive")" -le 134217728
shasum -a 256 "$archive" > SHA256SUMS
echo "$out"
trap - EXIT
