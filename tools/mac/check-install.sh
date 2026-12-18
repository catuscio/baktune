#!/bin/bash
# Run the packaged helper in a fresh home. Never write to the caller's profiles.
set -euo pipefail
res="$(cd "$1/Contents/Resources" && pwd)"
codesign --verify --deep --strict "$1"
home="$(mktemp -d /private/tmp/bktune-install.XXXXXXXX)"
trap 'rm -rf -- "$home"' EXIT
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
if env -i HOME="$home" "$res/../MacOS/BakTune" --player; then exit 1; fi
setup() {
  env -i HOME="$home" PATH=/usr/bin:/bin LANG=en_US.UTF-8 UV_OFFLINE="$offline" \
    /bin/bash "$res/setup.sh" "$@" >>"$home/log" 2>&1
}
offline=1
if setup --update; then exit 1; fi
test ! -e "$root/active"
test -z "$(find "$root" -name 'runtime.*' -print -quit)"
test ! -e "$res/uv"
if setup --engine; then exit 1; fi
setup --connect codex
chat="$(cat "$root/active")"
grep -q '^BAKTUNE_REGISTERED$' "$home/log"
grep -q -- --chat "$home/.codex/config.toml"
test ! -f "$home/.claude.json"
test ! -f "$home/Library/Application Support/Claude/claude_desktop_config.json"
offline=1
setup --connect codex
test "$(cat "$root/active")" = "$chat"
test "$(grep -c '^BAKTUNE_REGISTERED$' "$home/log")" = 1
python3 "$(dirname "$0")/check-player.py" "$home" --chat
cmp "$root/active" "$root/player-ready"
# A changed source revision requires a fresh runtime even for the same binary.
python3 - "$chat/.player.json" <<'PYBUILD'
import json, pathlib, sys
path = pathlib.Path(sys.argv[1])
pair = json.loads(path.read_bytes())
assert len(pair["build"]) == 64
path.write_text(json.dumps({**pair, "build": "old build"}))
PYBUILD
setup --connect codex
test "$(cat "$root/active")" != "$chat"
test ! -e "$root/player-ready"
setup --demo codex
test -x "$root/launch"
test -f "$home/.codex/config.toml"
test -f "$(cat "$root/active")/.player.json"
test ! -e "$home/.local/share/uv"
test -L "$(cat "$root/active")/.venv/bin/python"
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
setup --connect desktop
grep -q -- --chat "$home/Library/Application Support/Claude/claude_desktop_config.json"
if grep -q -- --chat "$home/.codex/config.toml"; then exit 1; fi
test "$(cat "$root/folder.txt")" = "$song"
test "$(cat "$root/active")" = "$old"
# A chat-enabled client must not inherit another client's preconnected song.
python3 "$(dirname "$0")/check-player.py" "$home" --chat
if setup --web "$song"; then exit 1; fi
test "$(cat "$root/active")" = "$old"
mv "$song" "$song.offline"
setup --update
mv "$song.offline" "$song"
test ! -e "$old"
now=$(cat "$root/active")
setup --repair
test "$now" = "$(cat "$root/active")"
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
test ! -e "$res/source/relay"
codesign --verify --deep --strict "$1"
echo "PASS: offline setup, idempotent repair, chat lifecycle, isolated legacy demo and folder, three profiles, update, removal, retention, local-only packaging, bundle integrity"
