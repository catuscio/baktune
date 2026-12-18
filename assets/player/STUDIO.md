# Studio

A local page for comparing aligned audio while a phrase loops. Use Python 3.12+ with uv to build it. The browser uses Web Audio and Canvas. No web framework, package manager or external service is needed at playback time.

## Choose a workflow

| Starting material | Tool | Output |
| --- | --- | --- |
| Nothing yet | `scripts/demo.py` | A generated practice session |
| Raw mono drum microphones and a timing map | [prepare and deliver](../../references/preflight.md) | A studio with dry fingerprints and a delivery plan |
| Exported listening mixes | `stems.py` | A listening studio with preview fingerprints |
| Existing arrays and attack measurements | `section.py` and `build.py` | A custom studio |

## Map existing exports

From the repository root, write a new manifest outside the repository. WAV input works by default. For trusted AIFF or FLAC files, use the [optional formats](../../docs/developer.md#optional-audio-formats) option for both scan and pack.

```sh
uv run --locked assets/player/stems.py scan /path/to/exported-files /path/to/mapping.json
```

A hint names a possible role based on the filename or directory. Check alternate takes, offsets, doubles, pans, duplicate mix layers, alignment, crossing edits and any unrecognized media. Confirm the file's downbeat and alignment with a known attack. Confirm every `use` value.

| Use | Meaning |
| --- | --- |
| `A`, `B` | Original and edited drum mix |
| `C` through `Z` | Additional complete drum versions |
| `part`, `vocal`, `click` | Independently switchable backing tracks |
| `micA`, `micB` | Matched isolated mic versions with the same `group` label |
| `invB` | A separate polarity test of B |
| `skip` | Exclude a file |

A `review` value blocks packaging. Supply aligned mono or stereo exports with the same length, origin and sample rate. Set a useful `label` on each track. Add these fields at the top level alongside `root` and `files`.

```json
{
  "song":"Example",
  "storage":"example-take-1",
  "bpm":120,
  "beats":4,
  "first":1,
  "aligned":true,
  "mode":"review",
  "locale":"en",
  "sections":[{"first":1,"last":2,"title":"Return"}]
}
```

`first` is the bar starting at sample zero. Section endpoints include the entire last bar. For final listening use `mode` set to `final` with B as the only drum mix plus any backing tracks. This path packages exports as supplied. It cannot recover multitrack edits from a mix.

```sh
uv run --locked assets/player/stems.py pack /path/to/mapping.json /path/to/new-studio
uv run --locked assets/player/serve_studio.py /path/to/new-studio --port 18775
```

Open [the player](http://127.0.0.1:18775/index.html?1). The server listens on loopback, serves the index and numbered section files, and exits after eight idle hours. Stop it with Ctrl+C. Use short windows to limit browser memory. Preview files contain recoverable audio. Treat them as private recordings.

## Controls and decisions

- Restart, play and loop are centered below the overview. Short screens also have a play button next to the clock. Open Details for Help on phones. In Swipe mode, drag the waveform divider or focus it with Tab and press the arrow keys. Shift moves it in larger steps.
- In Mixer, toggle Metronome or move its level slider to enable it. The setting follows the project across sections. A mapped click uses the recorded audio. Sections without a click use the fixed quarter-note grid with an accented downbeat. The metronome stays independent of backing tracks and never enters the delivery.
- Select a section at top left or use the arrow keys. Shift plus left or right visits a timing change. Space plays or pauses when a button or input does not own the key.
- Press an available version letter to switch in place. V toggles vocals when V is unused. The header shows the listening version even when its button scrolls out of view. The A button changes what you hear while the overlay retains the last comparison. Swipe reveals each side of the same timeline. Original is amber, comparison is blue.
- Drag a range on the main plot, use the zoom controls, or drag the overview and its handles. Fit returns to the full window. The underline in the overview marks bars flagged for vocal activity.
- Mixer changes listening levels and visible lanes independently. Check drums alone, add bass, guitars and vocals, then listen in mono. Monitoring settings never change the dry export.
- Approve records one choice per section, including A. Changing the listening selection leaves the approval in place. Use Undo to cancel, or Revisit to flag independently. Open Details for decision history and a JSON export. Export before clearing browser data.
- Decisions live under the studio's origin and project ID. Use a fresh ID if the section order or session changes. Approval requires a secure browser context such as loopback. An unverified previous approval needs another listen. Final mode omits decision controls.

## Build from arrays

Use `assets/player` on the Python import path. Each input array is floating point with shape (frames, 1) or (frames, 2).

```python
from pathlib import Path
from build import render
from section import write_section

root = Path("new-studio")
hashes = write_section(
    root,
    1,
    rate,
    dict(lo=5, hi=6, first=4, title="Fill", desc="Listen through the landing"),
    [("A", "Original", before), ("B", "Edit", after)],
    [("guitar", "Guitar", guitar), ("vox", "Vocals", vocals, 6)],
)
project = dict(
    song="Example",
    bpm=100,
    beats=4,
    ranges=["5–6"],
    storage="example-01",
    hashes={"1": hashes},
    lanes=[dict(key="guitar", label="Guitar")],
)
(root / "index.html").write_text(render(project), encoding="utf8")
```

One common monitoring gain per section reserves headroom for enabled parts and the configured maximum vocal boost. The player expects canonical 44-byte-header PCM16 WAV previews produced by the writer. To build a shell from JSON, run `uv run --locked assets/player/build.py config.json` with top-level `project` and optional `timing`. Use a new output. Add `mode="final"` to both writer and project for a single version.

## Data conventions

- Fixed 4/4 grid. `first` includes lead-in, `lo` and `hi` are review bars, and `originSec` optionally overrides the song time of sample zero. `ranges` and the folders `01`, `02` and so on share order. `titles` and `notes` map section numbers to text. Locale defaults to English and supports `ko`.
- Set `roles` on project or section, for example `{"v1":"vocal","guide":"click"}`. Supply isolated monitor `pairs` like `[{"label":"Room","a":"roomDry","b":"roomEdit"}]`. Configure `lanes` with key, label, short and visible. Missing parts are hidden. Lane indices always follow the original configuration.
- `cues` contains label and local seconds. `steps` contains bar, zero-based sixteenth slot and movement in ms. `active` lists bars with vocal signal. A `loopWindow` contains local seconds for start, end and anchor plus a label.
- `timing.rows` contains bar, zero-based sixteenth slot, instrument code, original offset in ms, movement in ms and optional reference offsets in lane order. Codes include K, S, H, T, F, R, C1 and C2. Omit unknown drum hits. Use null for unknown backing offsets. Markers inside a crossfade are estimates.
- `timing.cuts` uses song seconds. `info.localCuts` overrides it with local start seconds, duration seconds, cumulative delay ms and curve. `alternatives` supplies per-version cuts or explicit `shifts` keyed by bar and slot. Supply separate timing data when notes differ. An absent alternative uses the baseline markers.
- The optional paired display uses two measured four-note phrases. Set `project.pair` with section, in-bar start and length in seconds. Each `timing.demo` entry contains bar and four original/edited millisecond pairs relative to that bar. Omit this display for unrelated patterns. The [performance auditor](../../references/performance.md) handles arbitrary lane patterns.
