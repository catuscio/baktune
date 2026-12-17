#!/bin/bash
set -eu
umask 077
resources="$(cd "$(dirname "$0")" && pwd)"
root="$HOME/Library/Application Support/BakTune"
if [[ -L "$root" ]]; then echo "Linked BakTune directory" >&2; exit 1; fi
if [[ "${1:-}" = --web ]]; then
  echo "Choose a local AI client." >&2
  exit 1
fi
if [[ "$1" = --remove ]]; then
  cd "$resources/source"
  exec "$resources/uv" run --no-config --offline --no-project --managed-python --python 3.12 python -EsB tools/connect.py --remove
fi
if [[ "$1" = --update && ! -f "$root/active" ]]; then echo "먼저 박튠을 설치하세요." >&2; exit 1; fi
if [[ "$1" = --engine || ( "$1" != --update && "$#" -lt 2 ) ]]; then
  echo "Choose an agent to install BakTune." >&2
  exit 1
fi
mkdir -p "$root"
# A repeated Start click should not rebuild the audio environment or replace
# a running session. Only reuse the exact local package that was verified.
if [[ "$1" = --connect && $# = 2 && -f "$root/active" && ! -L "$root/active" ]]; then
  active=$(cat "$root/active")
  if [[ "$active" =~ ^"$root"/runtime\.[a-zA-Z0-9]{8}$ && ! -L "$active" && -x "$active/.venv/bin/python" && -f "$active/scripts/agent_session.py" ]]; then
    if "$active/.venv/bin/python" -EsB - "$active" "$resources/../MacOS/BakTune" <<'CHECK'
import hashlib, json, sys
from pathlib import Path
root = Path(sys.argv[1])
player = Path(sys.argv[2]).resolve(strict=True)
with player.open("rb") as f:
    expected = {"player": str(player), "sha256": hashlib.file_digest(f, "sha256").hexdigest()}
# A Python-only update can retain the same native executable. The stamped
# Info.plist also binds this runtime to the source revision in the bundle.
expected["build"] = hashlib.sha256((player.parents[1] / "Info.plist").read_bytes()).hexdigest()
raise SystemExit(json.loads((root / ".player.json").read_bytes()) != expected)
CHECK
    then
      cd "$active"
      [[ ! -f "${BAKTUNE_CANCEL:-}" ]] || exit 75
      exec .venv/bin/python -EsB tools/connect.py "$@"
    fi
  fi
fi
release=$(mktemp -d "$root/runtime.XXXXXXXX")
# Keep a failed staged runtime out of the activation path.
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
/usr/bin/ditto "$resources/source" .
export UV_PROJECT_ENVIRONMENT="$release/.venv"
"$resources/uv" sync --no-config --prerelease disallow --locked --no-dev --extra mcp --managed-python --python 3.12
check_cancel
song_check=$(.venv/bin/python -Es tools/mac/probe.py "$1")
.venv/bin/python -EsB - "$resources/../MacOS/BakTune" <<'PYTHON'
import hashlib, json, sys
from pathlib import Path
player = Path(sys.argv[1]).resolve(strict=True)
with player.open("rb") as stream:
    checksum = hashlib.file_digest(stream, "sha256").hexdigest()
build = hashlib.sha256((player.parents[1] / "Info.plist").read_bytes()).hexdigest()
Path(".player.json").write_text(json.dumps({"player": str(player), "sha256": checksum, "build": build}))
PYTHON
check_cancel
.venv/bin/python -Es tools/connect.py "$@"
if [[ "$song_check" = BAKTUNE_SONG_analysis ]]; then echo "$song_check"; fi
