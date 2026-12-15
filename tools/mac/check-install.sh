#!/bin/bash
# Run the packaged helper in a fresh home. Never write to the caller's profiles.
set -euo pipefail
res="$(cd "$1/Contents/Resources" && pwd)"
codesign --verify --deep --strict "$1"
home="$(mktemp -d /private/tmp/bktune-install.XXXXXXXX)"
echo "$home"
root="$home/Library/Application Support/BakTune"
song="$home/테스트 곡"
mkdir -p "$song" "$root/Reviews"
echo keep > "$root/Reviews/check"
python3 - "$song" <<'PYTEST'
import sys, wave
from pathlib import Path
for name in ("Kick", "Snare"):
    with wave.open(str(Path(sys.argv[1])/(name+".wav")), "wb") as w:
        w.setparams((1, 3, 48000, 0, "NONE", ""))
        w.writeframes(bytes(3 * 48000 * 4))
PYTEST
if "$res/../MacOS/Player"; then exit 1; fi
setup() {
  env -i HOME="$home" PATH=/usr/bin:/bin LANG=en_US.UTF-8 UV_OFFLINE="$offline" \
    /bin/bash "$res/setup.sh" "$@" >>"$home/log" 2>&1
}
offline=1
if setup --demo codex; then exit 1; fi
test ! -e "$root/active"
test -z "$(find "$root" -name 'runtime.*' -print -quit)"
offline=0
if setup --engine; then exit 1; fi
setup --demo codex
test -x "$root/launch"
test -f "$home/.codex/config.toml"
test -f "$(cat "$root/active")/.player.json"
du -sh "$root" "$home/.local/share/uv"
offline=1
setup --demo codex desktop claude
test ! -s "$root/folder.txt"
test ! -e "$root/player-ready"
python3 "$(dirname "$0")/check-player.py" "$home"
cmp "$root/active" "$root/player-ready"
setup "$song" codex desktop claude
test ! -e "$root/player-ready"
python3 "$(dirname "$0")/check-player.py" "$home"
cmp "$root/active" "$root/player-ready"
old="$(cat "$root/active")"
test -f "$old/scripts/desktop_worker.py"
test "$(cat "$root/folder.txt")" = "$song"
if setup --web "$song"; then exit 1; fi
test "$(cat "$root/active")" = "$old"
setup --update
test ! -e "$old"
test "$(cat "$root/folder.txt")" = "$song"
for config in "$home/.codex/config.toml" "$home/.claude.json" "$home/Library/Application Support/Claude/claude_desktop_config.json"; do
  grep -q baktune "$config"
done
setup --remove
test ! -e "$root/active"
test ! -e "$root/launch"
test -d "$song"
test "$(cat "$root/Reviews/check")" = keep
for config in "$home/.codex/config.toml" "$home/.claude.json" "$home/Library/Application Support/Claude/claude_desktop_config.json"; do
  if grep -q baktune "$config"; then exit 1; fi
done
setup --web "$song"
test -f "$root/web-only"
test -x "$root/launch"
test "$(cat "$root/folder.txt")" = "$song"
runtime="$(cat "$root/active")"
(cd "$runtime" && HOME="$home" .venv/bin/python -EsB -c 'import relay.device')
if setup --demo codex; then exit 1; fi
test "$(cat "$root/active")" = "$runtime"
setup --update
test -f "$root/web-only"
test "$(cat "$root/folder.txt")" = "$song"
setup --remove
test ! -e "$root/web-only"
test ! -e "$root/active"
codesign --verify --deep --strict "$1"
echo "PASS: offline failure, retry, agent-only demo, three profiles, update, removal, retention, web-only scope, bundle integrity"
