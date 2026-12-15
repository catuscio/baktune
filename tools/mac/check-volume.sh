#!/bin/bash
# Mount only our own sparse image. No physical disk or existing project is touched.
set -euo pipefail
cd "$(dirname "$0")/../.."
work=$(mktemp -d /private/tmp/baktune-volume.XXXXXXXX)
export HOME="$work"
volume="$work/drive"
attached=0
cleanup() {
    if (( attached )); then diskutil eject "$volume" || return 1; fi
    if [[ "$work" == /private/tmp/baktune-volume.???????? ]]; then
        rm -rf "$work"
    fi
}
trap cleanup EXIT
hdiutil create -quiet -size 128m -type SPARSE -fs APFS -volname BakTuneQA "$work/test"
attach() {
    hdiutil attach -quiet -nobrowse -mountpoint "$volume" "$work/test.sparseimage"
    attached=1
}
attach
export PYTHONPATH="$PWD/scripts"
.venv/bin/python - <<'PY'
from pathlib import Path
from demo import make_demo
from projects import dispatch
h = Path.home()
source = h / "drive" / "녹음"
make_demo(source)
project = str(h / "Test.baktune")
folder = str(source / "raw")
tracks = dispatch(dict(action="scan", folder=folder))["tracks"]
state = dispatch(dict(action="create", project=project, folder=folder, bpm=120,
                      microphones=[t["id"] for t in tracks]))
assert state["ready"]
dispatch(dict(action="cache_location", folder=str(h/"drive")))
assert not dispatch(dict(action="analyze", project=project))["cached"]
PY
diskutil eject "$volume"
attached=0
.venv/bin/python - <<'PY'
from pathlib import Path
from projects import dispatch
project = str(Path.home() / "Test.baktune")
state = dispatch(dict(action="open", project=project))
assert not state["ready"] and all(t["status"] == "missing" for t in state["tracks"])
try:
    dispatch(dict(action="storage", project=project))
except ValueError:
    pass
else:
    raise RuntimeError("Cache silently fell back")
PY
attach
.venv/bin/python - <<'PY'
from pathlib import Path
from projects import dispatch
project = str(Path.home() / "Test.baktune")
assert dispatch(dict(action="open", project=project))["ready"]
assert dispatch(dict(action="analyze", project=project))["cached"]
print("PASS: APFS disconnect, missing files, cache refusal and verified remount")
PY
