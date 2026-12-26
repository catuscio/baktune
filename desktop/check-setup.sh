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
  # Reopen the saved selection in a second process with a different locale.
  if [[ "$language" == en ]]; then
    cp "$work/ko/.orb" "$home/.orb"
  else
    printf 'unrecognized' > "$home/.orb"
  fi
  if [[ -n "${BAKTUNE_SCREENSHOTS:-}" ]]; then touch "$home/.screens"; fi
  args=(--setup-probe)
  if [[ "$language" == en ]]; then args+=(--english); fi
  HOME="$home" CFFIXED_USER_HOME="$home" BAKTUNE_PROBE_HOME="$home" \
    "$binary" "${args[@]}" >"$home/log" 2>&1 &
  pid=$!
  # Leave room for a cold start and the probe's own 75-second deadline.
  for _ in {1..450}; do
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
  test ! -e "$home/Library/Application Support/BakTune/AnalysisPacks"
  test "$(cat "$home/.library")" = sessions
  test "$(cat "$home/.orb")" = ocean
  test "$(cat "$home/.repository")" = https://github.com/catuscio/baktune
  if [[ -n "${BAKTUNE_SCREENSHOTS:-}" ]]; then
    mkdir -p "$BAKTUNE_SCREENSHOTS"
    for palette in lilac sorbet sunset citrus ocean; do
      test -s "$home/dock-$palette.tiff"
      cp "$home/dock-$palette.tiff" "$BAKTUNE_SCREENSHOTS/dock-$palette-$language.tiff"
    done
    for view in home home-missing packs pack-modes packs-alternate settings home-alternate settings-alternate shortcuts shortcuts-more \
      tempo recordings setup player analyzing measured shared proposed preparing comparison-stopped preview comparison comparison-alternate \
      fallback interrupted orb-sorbet orb-sunset orb-citrus orb-ocean; do
      cp "$home/$view.png" "$BAKTUNE_SCREENSHOTS/$view-$language.png"
    done
  fi
done
