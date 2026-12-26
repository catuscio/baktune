#!/bin/bash
# All executables and dependencies come from this signed application.
set -euo pipefail
umask 077
resources="$(cd "$(dirname "$0")" && pwd -P)"
python="$resources/runtime/bin/python3"
root="$HOME/Library/Application Support/BakTune"
[[ ! -L "$root" && -x "$python" && -f "$resources/source/tools/connect.py" ]] || exit 1
case "${1:-}" in
  --remove)
    cd "$resources/source"
    exec "$python" -EsB tools/connect.py --remove ;;
  --repair|--update)
    [[ $# = 1 && -f "$root/active" && ! -L "$root/active" ]] || exit 1 ;;
  --demo|--connect|/*) [[ $# -ge 2 ]] || exit 64 ;;
  *) exit 64 ;;
esac
mkdir -p "$root"
player="$resources/../MacOS/BakTune"
# Repeated connections and startup repair are idempotent. Never execute the
# interpreter pointed to by an old or relocated installation during migration.
if [[ "$1" = --repair || "$1" = --connect ]] && [[ -f "$root/active" && ! -L "$root/active" ]]; then
  active=$(cat "$root/active")
  if [[ "$active" =~ ^"$root"/runtime\.[a-zA-Z0-9]{8}$ && ! -L "$active" && -f "$active/.embedded" && -x "$active/.venv/bin/python" && -f "$active/scripts/agent_session.py" ]] &&
     "$python" -EsB "$resources/source/tools/mac/pairing.py" check "$active" "$player" && cmp -s "$root/launch" "$resources/source/tools/mac/launch"; then
    if [[ "$1" = --repair ]]; then exit 0; fi
    cd "$active"
    [[ ! -f "${BAKTUNE_CANCEL:-}" ]] || exit 75
    exec "$python" -EsB tools/connect.py "$@"
  fi
fi
# A running player must keep its exact runtime and recording scope.
[[ "${BAKTUNE_REUSE_ONLY:-}" != 1 ]] || exit 1
if [[ "$1" = --repair ]]; then set -- --update; fi
release=$(mktemp -d "$root/runtime.XXXXXXXX")
cleanup() {
  if [[ ! -e "$root/active" ]] || [[ -r "$root/active" && "$(cat "$root/active")" != "$release" ]]; then
    [[ "$release" == "$root"/runtime.???????? ]] && /bin/rm -rf -- "$release"
  fi
}
trap cleanup EXIT
check_cancel() {
  if [[ -n "${BAKTUNE_CANCEL:-}" && -f "$BAKTUNE_CANCEL" ]]; then exit 75; fi
}
check_cancel
cd "$release"
# Keep versioned agent scripts for the existing runtime identity checks.
# The interpreter and native packages stay inside the application bundle.
/usr/bin/ditto "$resources/source" .
mkdir -p .venv/bin
ln -s "$python" .venv/bin/python
printf '1\n' > .embedded
"$python" -EsB tools/mac/pairing.py bind "$release" "$player"
check_cancel
song_check=$("$python" -EsB tools/mac/probe.py "$1")
check_cancel
"$python" -EsB tools/connect.py "$@"
if [[ "$song_check" = BAKTUNE_SONG_analysis ]]; then echo "$song_check"; fi
