#!/bin/bash
# Exercise the real WKWebView in two separate processes with a disposable song.
set -euo pipefail
cd "$(dirname "$0")"
binary=src-tauri/target/release/baktune-desktop
case "${1:-}" in
    "") ./build.sh --features probe ;;
    --intel)
        ./build.sh --features probe --target x86_64-apple-darwin
        binary=src-tauri/target/x86_64-apple-darwin/release/baktune-desktop ;;
    *) echo "Usage: $0 [--intel]" >&2; exit 2 ;;
esac
export BAKTUNE_PROBE_HOME
BAKTUNE_PROBE_HOME=$(mktemp -d /private/tmp/baktune-test.XXXXXXXX)
h="$BAKTUNE_PROBE_HOME"
echo "Synthetic QA files: $h"
touch "$h/.probe"
run_probe(){
    log="$h/$1.log"
    HOME="$h" CFFIXED_USER_HOME="$h" "$binary" >"$log" 2>&1 &
    pid=$!
    trap 'kill -TERM "$pid" 2>/dev/null || true' EXIT
    for _ in {1..240}; do
        grep -Eq '^PROBE (DONE|ERROR)' "$log" && break
        sleep 0.2
    done
    grep -v '^PROBE PCM' "$log"
    grep -qx "PROBE DONE $2" "$log"
    # Interrupt only our disposable first-run process after the save was acknowledged.
    if [[ "$1" == first ]]; then
        kill -KILL "$pid"
    else
        kill -TERM "$pid"
    fi
    wait "$pid" || true
    trap - EXIT
}
py=../.venv/bin/python
snapshot="$h/Library/Application Support/BakTune/Paper Lanterns.baktune/decisions/snapshot.json"
run_probe first 2
"$py" ../scripts/demo.py "$h/paper-v1"
"$py" ../scripts/delivery.py build "$h/paper-v1/plan.json" "$snapshot" "$h/export" >"$h/build.log"
run_probe restart 5
run_probe language 5
PYTHONPATH=../scripts "$py" - "$h" <<'PYFIXTURE'
import json
import sys
from pathlib import Path
from test_strings_export import IsolatedTests
case = IsolatedTests()
case.setUp()
try:
    folder = Path(sys.argv[1]) / "strings"
    folder.mkdir()
    (folder / "output").mkdir()
    case.manifest = folder / "spec.json"
    case.studio = folder / "studio"
    for source in case.targets:
        Path(source).rename(folder / Path(source).name)
    for row in case.spec["sections"]:
        row.update(target=str(folder/"0.wav"), linked=[str(folder/"1.wav")], backing={"Drums":str(folder/"2.wav")})
    case.prepare()
    (folder/"snapshot.json").write_text(json.dumps(case.state))
finally:
    case.doCleanups()
PYFIXTURE
export BAKTUNE_SONG_PROBE=1
run_probe song 5
test "$(find "$h/strings/output" -name '*.wav' | wc -l)" -eq 4
test "$(find "$h/strings/output" -name receipt.json | wc -l)" -eq 3
grep -q "PROBE English OK" "$h/language.log"
if "$py" ../scripts/delivery.py build "$h/paper-v1/plan.json" "$snapshot" "$h/blocked" >"$h/blocked.log" 2>&1; then
    exit 1
fi
grep -q "flagged approval in section 1" "$h/blocked.log"
test ! -e "$h/blocked"
"$py" ../scripts/delivery.py verify "$h/export/Drums/group.json" "$h/export/Drums.zip" --receipt "$h/export/receipt.json" >"$h/verify.log"
"$py" check_audio.py "$h"
