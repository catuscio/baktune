#!/bin/bash
# Use only a private disposable project copy. This probe does not make decisions.
set -euo pipefail
cd "$(dirname "$0")"
h=${1:?Pass a disposable /private/tmp directory containing QA.baktune}
[[ "$h" == /private/tmp/* && -d "$h/QA.baktune" && ! -L "$h/QA.baktune" && -f "$h/.probe" ]]
binary=src-tauri/target/release/baktune-desktop
BAKTUNE_PROBE_HOME="$h" HOME="$h" CFFIXED_USER_HOME="$h" "$binary" >"$h/check.log" 2>&1 &
pid=$!
trap 'kill -TERM "$pid" 2>/dev/null || true' EXIT
for _ in {1..300}; do
    grep -Eq '^PROBE (DONE|ERROR)' "$h/check.log" && break
    sleep .2
done
grep -x 'PROBE DONE fixture A/B/A unchanged' "$h/check.log"
