#!/bin/bash
set -eu
umask 077
resources="$(cd "$(dirname "$0")" && pwd)"
root="$HOME/Library/Application Support/BakTune"
mkdir -p "$root"
release=$(mktemp -d "$root/runtime.XXXXXXXX")
cd "$release"
/usr/bin/ditto "$resources/source" .
export UV_PROJECT_ENVIRONMENT="$release/.venv"
"$resources/uv" sync --no-config --prerelease disallow --locked --no-dev --extra mcp --managed-python --python 3.12
.venv/bin/python -Es scripts/mcp_server.py --help >/dev/null
.venv/bin/python -Es tools/connect.py "$@"
