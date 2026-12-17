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
Path(".player.json").write_text(json.dumps({"player": str(player), "sha256": checksum}))
PYTHON
check_cancel
.venv/bin/python -Es tools/connect.py "$@"
if [[ "$song_check" = BAKTUNE_SONG_analysis ]]; then echo "$song_check"; fi
