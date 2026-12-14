#!/bin/bash
set -eu
umask 077
resources="$(cd "$(dirname "$0")" && pwd)"
root="$HOME/Library/Application Support/BakTune"
if [[ -L "$root" ]]; then echo "Linked BakTune directory" >&2; exit 1; fi
if [[ "$1" = --remove ]]; then
  cd "$resources/source"
  exec "$resources/uv" run --no-config --offline --no-project --managed-python --python 3.12 python -Es tools/connect.py --remove
fi
if [[ "$1" = --update && ! -f "$root/active" ]]; then echo "먼저 박튠을 설치하세요." >&2; exit 1; fi
mkdir -p "$root"
release=$(mktemp -d "$root/runtime.XXXXXXXX")
cd "$release"
/usr/bin/ditto "$resources/source" .
export UV_PROJECT_ENVIRONMENT="$release/.venv"
"$resources/uv" sync --no-config --prerelease disallow --locked --no-dev --extra mcp --managed-python --python 3.12
.venv/bin/python -Es scripts/mcp_server.py --help >/dev/null
.venv/bin/python -Es tools/connect.py "$@"
