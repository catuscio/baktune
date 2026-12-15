#!/bin/bash
# Exercise a real pre-Astryx writer against today's reader, using synthetic WAVs.
set -euo pipefail
cd "$(dirname "$0")/.."
base=5667142e238074f6cddc34419170ff544e6b66ac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
git archive "$base" scripts assets | tar -xf - -C "$work"
py="$PWD/.venv/bin/python"
export HOME="$work"
export TMPDIR="$work"
(
 cd "$work/scripts"
 "$py" - <<'PY'
import json
from pathlib import Path
from test_song_review import SongReview
case = SongReview()
case.setUp()
view = case.save(case.save(case.prepare(), 1, "C"), 2, "A")
release = case.export(view)
Path("../baseline.json").write_text(json.dumps([case.project, view["saved"], release["export"]]))
# Keep the synthetic project for the separate reader process.
import os
os._exit(0)
PY
)
(
 cd scripts
 "$py" - <<'PY'
import json
from pathlib import Path
from projects import dispatch
project, saved, original = json.loads((Path.home() / "baseline.json").read_text())
def call(action, **args):
    return dispatch(dict(project=project, action=action, **args))
view = call("song_open")
assert view["saved"] == saved and view["complete"]
assert view["delivery"]["export"] == original
new = call("song_export", review=view["review"], revision=view["revision"])
assert new["verified"]
def audio(root):
    return {p.name:p.read_bytes() for p in (Path(root)/"Drums").glob("*.wav")}
old = audio(original)
assert len(old) == 4 and old == audio(new["export"])
print("PASS: pre-Astryx approvals, history, resume and four WAVs")
PY
)
