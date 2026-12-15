#!/bin/bash
# Local diagnostics only. No credential prompts, signing, account access or uploads.
set -euo pipefail
[[ "$(uname -s)" == Darwin ]] || { echo "Run this check on macOS." >&2; exit 2; }
missing=0
for tool in codesign security spctl; do
  command -v "$tool" >/dev/null || { echo "Missing $tool"; missing=1; }
done
for tool in notarytool stapler; do
  xcrun --find "$tool" >/dev/null 2>&1 || { echo "Missing $tool"; missing=1; }
done
if identities="$(security find-identity -v -p codesigning 2>/dev/null)"; then
  if ! grep -Fq '"Developer ID Application: ' <<<"$identities"; then
    echo 'No usable Developer ID Application identity was found in the current keychain search list.'
    missing=1
  elif [[ -z "${BAKTUNE_SIGN_ID:-}" ]]; then
    echo 'Set BAKTUNE_SIGN_ID to the full Developer ID Application identity name.'
    missing=1
  elif [[ "$BAKTUNE_SIGN_ID" != 'Developer ID Application: '* || "$BAKTUNE_SIGN_ID" == *$'\n'* ]] || ! grep -Fq "\"$BAKTUNE_SIGN_ID\"" <<<"$identities"; then
    echo 'The selected Developer ID Application identity is unavailable.'
    missing=1
  fi
else
  echo 'Cannot read the keychain identity list.'
  missing=1
fi
if [[ ! "${BAKTUNE_TEAM_ID:-}" =~ ^[A-Z0-9]{10}$ ]]; then
  echo 'Set BAKTUNE_TEAM_ID to the ten-character Apple Developer team ID.'
  missing=1
elif [[ "${BAKTUNE_SIGN_ID:-}" != *" ($BAKTUNE_TEAM_ID)" ]]; then
  echo 'The team ID does not match the selected identity.'
  missing=1
fi
if [[ -z "${BAKTUNE_NOTARY_PROFILE:-}" ]]; then
  echo 'Set BAKTUNE_NOTARY_PROFILE to a saved notarytool profile name.'
  missing=1
fi
if (( missing )); then exit 1; fi
echo 'PASS local signing prerequisites. Profile authentication and notarization were not attempted.'
