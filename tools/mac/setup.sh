#!/bin/bash
set -eu
umask 077
resources="$(cd "$(dirname "$0")" && pwd)"
root="$HOME/Library/Application Support/BakTune"
if [[ -L "$root" ]]; then echo "Linked BakTune directory" >&2; exit 1; fi
if [[ "$1" = --remove ]]; then
  cd "$resources/source"
  exec "$resources/uv" run --no-config --offline --no-project --managed-python --python 3.12 python -EsB tools/connect.py --remove
fi
if [[ "$1" = --update && ! -f "$root/active" ]]; then echo "먼저 박튠을 설치하세요." >&2; exit 1; fi
if [[ "$1" = --engine ]]; then
  if [[ -f "$root/active" ]]; then
    set -- --update
  elif [[ -e "$root/folder.txt" ]]; then
    echo "이전 설치의 녹음 폴더를 확인하세요. 설치 또는 녹음 폴더 변경을 선택해 주세요." >&2
    exit 1
  else
    set -- --demo
  fi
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
.venv/bin/python -Es tools/mac/probe.py
check_cancel
.venv/bin/python -Es tools/connect.py "$@"
