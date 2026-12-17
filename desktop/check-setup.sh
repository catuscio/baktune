#!/bin/bash
# The setup probe is compiled only with the probe feature. No user profiles.
set -euo pipefail
binary="${1:?Pass a probe build of baktune-desktop}"
work="$(mktemp -d /private/tmp/baktune-setup.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
for language in ko en; do
  home="$work/$language"
  mkdir "$home"
  touch "$home/.probe"
  if [[ -n "${BAKTUNE_SCREENSHOTS:-}" ]]; then touch "$home/.screens"; fi
  args=(--setup-probe)
  if [[ "$language" == en ]]; then args+=(--english); fi
  HOME="$home" CFFIXED_USER_HOME="$home" BAKTUNE_PROBE_HOME="$home" \
    "$binary" "${args[@]}" >"$home/log" 2>&1 &
  pid=$!
  for _ in {1..150}; do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.2
  done
  if kill -0 "$pid" 2>/dev/null; then
    kill -TERM "$pid" || true
    echo "Setup probe timed out ($language)" >&2
  fi
  status=0
  wait "$pid" || status=$?
  cat "$home/log"
  test "$status" = 0
  grep -q "^PASS $language " "$home/log"
  test ! -e "$home/Library/Application Support/BakTune/active"
  if [[ -n "${BAKTUNE_SCREENSHOTS:-}" ]]; then
    mkdir -p "$BAKTUNE_SCREENSHOTS"
    for view in home home-missing settings home-alternate settings-alternate; do
      cp "$home/$view.png" "$BAKTUNE_SCREENSHOTS/$view-$language.png"
    done
  fi
done
