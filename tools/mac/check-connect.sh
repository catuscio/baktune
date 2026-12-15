#!/bin/bash
# No installation, configuration changes, release requests or signing service calls.
set -euo pipefail
cd "$(dirname "$0")/../.."
app="${1:?Pass the local Connect preview .app}"
work=$(mktemp -d /private/tmp/baktune-connect.XXXXXXXX)
mkdir "$work/home"
cmp assets/brand/app-light.icns "$app/Contents/Resources/AppIcon.icns"
test "$(plutil -extract CFBundleIconFile raw "$app/Contents/Info.plist")" = AppIcon
xcrun swiftc -parse-as-library tools/mac/{Language,UpdateCheck,CheckUpdatesTests}.swift -o "$work/test"
"$work/test"
probe() {
  HOME="$work/home" CFFIXED_USER_HOME="$work/home" "$1" --probe-only "${@:3}" > "$work/$2.log"
  grep -q '^PASS' "$work/$2.log"
  echo "PASS $2 UI. Screenshot $(tail -1 "$work/$2.log")"
}
probe "$app/Contents/MacOS/Connect" arm64
probe "$app/Contents/MacOS/Connect" arm64-en --english
if [[ "${2:-}" == --intel ]]; then
  # Only the installer UI is exercised. Never bundle an ARM uv in an Intel release.
  helper="$work/Intel.app/Contents"
  mkdir -p "$helper/MacOS" "$helper/Resources"
  cp "$app/Contents/Info.plist" "$helper/"
  ditto "$app/Contents/Resources/UI" "$helper/Resources/UI"
  xcrun swiftc -parse-as-library -Osize -target x86_64-apple-macos13 \
    tools/mac/{Connect,Language,UpdateCheck}.swift -o "$helper/MacOS/Connect"
  lipo "$helper/MacOS/Connect" -verify_arch x86_64
  probe "$helper/MacOS/Connect" x86_64
fi
