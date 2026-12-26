#!/bin/bash
# Exercise the real WKWebView in two separate processes with a disposable song.
set -euo pipefail
cd "$(dirname "$0")"
for script in probe.js live-probe.js connect-probe.js; do node --check "$script"; done
binary=src-tauri/target/release/baktune-desktop
case "${1:-}" in
    "") ./build.sh --features probe ;;
    --intel)
        ./build.sh --features probe --target x86_64-apple-darwin
        binary=src-tauri/target/x86_64-apple-darwin/release/baktune-desktop ;;
    *) echo "Usage: $0 [--intel]" >&2; exit 2 ;;
esac
if [[ "$(uname -s)" == Darwin ]]; then ./check-setup.sh "$binary"; fi
export BAKTUNE_PROBE_HOME
BAKTUNE_PROBE_HOME=$(mktemp -d /private/tmp/baktune-test.XXXXXXXX)
h="$BAKTUNE_PROBE_HOME"
echo "Synthetic QA files: $h"
touch "$h/.probe"
cleanup_probe(){
    if [[ -n "${pid:-}" ]]; then kill -TERM "$pid" 2>/dev/null || true; fi
    if [[ "${BAKTUNE_KEEP_TEST_HOME:-}" != 1 && "$h" = /private/tmp/baktune-test.???????? && -f "$h/.probe" ]]; then
        rm -rf -- "$h"
    fi
}
trap cleanup_probe EXIT
suggest_note(){
    HOME="$h" CFFIXED_USER_HOME="$h" PYTHONPATH=../scripts "$py" - <<'PYNOTE'
import asyncio
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from project_link import HOME, register_project

async def suggest():
    assert (Path.home() / ".probe").is_file()
    server = FastMCP("Test")
    register_project(server, HOME, Path.home() / "paper-v1/raw")
    _, snapshot = await server.call_tool("current_project", {})
    _, note = await server.call_tool("suggest_song_note", {
        "token": snapshot["token"], "text": "Follow the arpeggio", "first": 3, "last": 4,
    })
    assert note["status"] == "hypothesis"

asyncio.run(suggest())
PYNOTE
}
run_probe(){
    log="$h/$1.log"
    HOME="$h" CFFIXED_USER_HOME="$h" "$binary" >"$log" 2>&1 &
    pid=$!
    for _ in {1..600}; do
        if [[ "$1" = song && ! -f "$h/.note" && -s "$support/DesktopLink/shared.json" ]]; then
            suggest_note
            touch "$h/.note"
        fi
        grep -Eq '^PROBE (DONE|ERROR)' "$log" && break
        sleep 0.2
    done
    grep -v '^PROBE PCM' "$log"
    grep -qx "PROBE DONE $2" "$log"
    # Interrupt only our disposable first-run process after the save was acknowledged.
    if [[ "$1" == first ]]; then
        kill -KILL "$pid"
    elif [[ "$1" == song || "$1" == menu ]]; then
        for _ in {1..100}; do
            kill -0 "$pid" 2>/dev/null || break
            sleep 0.1
        done
        if kill -0 "$pid" 2>/dev/null; then echo "Player did not close"; exit 1; fi
        wait "$pid"
        pid=
        "$py" -c 'import json, sys; assert json.load(open(sys.argv[1]))["sections"][0]["ms"] == int(sys.argv[2])' "$h/Band.baktune/draft.json" "$3"
        echo "Draft committed before exit ($1)"
        return
    else
        kill -TERM "$pid"
    fi
    wait "$pid" || true
    pid=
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
import numpy as np
from demo import RATE, synth
from studio import audio_io
from test_strings_export import IsolatedTests

# Same song, independent performances. Exercise mixed formats and backing tails.
raw = Path(sys.argv[1]) / "paper-v1/raw"
_, band, _ = synth()
for i, name in enumerate(("Guitar", "Bass")):
    signal = np.roll(band[:, i], round(RATE * 0.018))
    source = np.column_stack((signal, 0.8 * signal)) if not i else signal
    audio_io.write(raw / f"{5 + 3*i:02} {name} DI.wav", source, RATE, subtype="FLOAT" if not i else "PCM_24")
    audio_io.write(raw / f"{6 + 3*i:02} {name} Amp.wav", np.roll(signal, 3) * 0.7, RATE, subtype="PCM_24")
    audio_io.write(raw / f"{7 + 3*i:02} {name} Double.wav", band[:-1700, i] * 0.5, RATE, subtype="PCM_24")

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
support="$h/Library/Application Support/BakTune"
printf '%s' "$h/paper-v1/raw" > "$support/folder.txt"
export BAKTUNE_SONG_PROBE=1
run_probe song 5 -17
if [[ "$(uname -s)" == Darwin ]]; then BAKTUNE_MENU_PROBE=1 run_probe menu 5 -21; fi
grep -q "PROBE Song notes confirmed, restored and forgotten" "$h/song.log"
for instrument in Drums Guitar Bass; do
    grep -q "PROBE $instrument project and approved export OK" "$h/song.log"
    test "$(find "$h/strings/$instrument.baktune/exports" -name "$instrument.zip" | wc -l)" -eq 1
done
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
if [[ "$(uname -s)" == Darwin ]]; then
    PYTHONPATH=../scripts "$py" check_live.py "$binary" --locale en
    PYTHONPATH=../scripts "$py" check_live.py "$binary" --locale ko
    PYTHONPATH=../scripts "$py" check_live.py "$binary" --locale en --instrument guitar
    PYTHONPATH=../scripts "$py" check_live.py "$binary" --locale ko --instrument bass
fi
