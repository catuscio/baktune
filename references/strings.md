# Earlier guitar and bass CLI projects

For a new session use the [common project workflow](../docs/local-mcp.md#work-with-a-desktop-song). These commands are for older manifests and use the repository root or a full CLI installation. Keep the inputs, manifest and each new output directory outside it. Use aligned mono or stereo WAVs, fixed 4/4 and a common origin. Each section covers whole bars, at most 20 seconds. If the files are already trimmed to bar 5 set `source_first` to 5. Otherwise it defaults to 1. A render uses a new directory. Give every changed review a fresh storage name.

## Example

Save as `/audio/take.json`. This example assumes two bars at 120 BPM. Verify the named times against the actual performance before rendering.

```json
{
  "song": "Answer",
  "storage": "answer-v1",
  "bpm": 120,
  "sections": [{
    "first": 1, "last": 2, "title": "Return",
    "target": "/audio/bass.wav",
    "backing": {"Kick": "/audio/kick.wav", "Band": "/audio/rest.wav"},
    "reference": "Kick", "division": 16, "style": "finger",
    "expected_accents": 2, "phrase": "Low, high",
    "variants": [
      {"label": "Later", "transitions": [[200,600,12],[1700,2200,0]]},
      {"label": "Spread", "stretch": true, "transitions": [[200,600,12],[1700,2200,0]]}
    ]
  }]
}
```

```sh
uv run --locked --no-dev scripts/bass.py /audio/take.json /audio/measure --analyze
uv run --locked --no-dev scripts/bass.py /audio/take.json /audio/review
uv run --locked --no-dev assets/player/serve_studio.py /audio/review --port 18775
```

Substitute `scripts/guitar.py` for guitar. For an isolated fill with quiet handles replace the entire variants array with a section field `"ms": -12`. See the [quiet phrase example](guitar.md). Analysis accepts sections without edit plans and writes only analysis.json. Inspect it before choosing transition windows.

## Compact measurements

Read a section without analyzing it again with `./baktune notes /audio/measure --section 1 --offset 0 --limit 24` in the checkout. Installed skills can run `scripts/note_window.py` with the same arguments. MCP clients can request `strings(compact=true)` and follow `next` with `string_notes(id, offset=next)`. The default response without compact keeps the original notes and rank.

- Samples are section-relative. Positive grid and reference deltas are late. A reference median requires at least three unambiguous pairs.
- Hold and gap are estimates from the level drop. A missing release remains unknown. Listen through the next target, especially with a held bass line or connected guitar notes.
- Analysis reports compare the RMS of up to 40 ms from each marker against the strongest such attack in this section. Low levels can be a ghost, bleed, a misplaced marker or a quieter intentional accent. Never change gain automatically.
- Pitch change compares the early and late medians of a sustained contour in semitones. Sparse evidence, large jumps, chords and very short notes return null. A moving contour suggests checking a gesture by ear. It cannot distinguish a bend from a slide or prove a separate pick.
- Review reports made before this feature remain readable. Compact clues do not affect existing dry hashes or approval maps.

## Input and constraints

- The first file is the analysis source. Optional `linked` is an array of aligned WAV paths from that same performance, such as an amp alongside a DI. They share a sample map. Preview monitoring averages linked signals with equal weights, duplicating mono across stereo when needed. Check the actual recorded polarity before using this mix. Independent doubles go into named backing layers. Exclude the target and any repeated layers from the backing.
- Choose a backing name as `reference`. Matching uses an exclusive neighborhood up to 75 ms and 44% of a grid interval. A missing or competing match yields null. Set `reference_samples` for known events. Check shared intent before interpreting a difference. Positive deltas mean the target was later.
- `division` is slots per 4/4 bar, one of 4, 8, 12, 16, 24, 32, 48 or 64. The detector uses a longer window for finger, bass, legato and slide styles. Strum allows wider spacing. Chord and strum omit the single-pitch contour. Other styles use the short window. The grid never dictates the edit.
- Supply `marker_samples` as sorted unique section-relative sample positions after reviewing candidates. Set `expected_notes`, `expected_accents` and `phrase` independently. Changing the annotation never creates, removes or moves audio. By default each displayed marker is protected. Override `protect` with a reviewed list of protected sample positions only when necessary. Include all real attacks.
- A is original. Each B–Z alternative starts from A. Each transition is [left bound ms, right bound ms, new absolute delay ms] relative to the section. Keep the windows disjoint and clear of both source and shifted attacks. Delays must fit the available source handles and apply until the next transition. End at zero. For one note, place two windows around it. Reject a window that touches any expression to preserve.
- The splice search compares candidate sizes, waveform similarity, low-band change and gain curves. Experimental `stretch` distributes a delay change among multiple matched overlaps in the selected windows. A single join can sound cleaner. It needs wider handles and may repeat or soften details. Inspect the warning flag, listen to both joins and reject audible modulation. See [research](guitar-bass-research.md).

## Listen and annotate

Open http://127.0.0.1:18775/index.html?1. Open the analysis drawer and toggle candidate marks, release brackets or the pitch trace on the original. A missing contour means there was insufficient periodic evidence or the part was marked polyphonic. Octave errors are possible. Release estimates require a sustained drop. A missing release is unknown. The display compares A with the last selected edit even while listening to A. Solo the target, add the reference, then check the full mix and mono.

Edit technique, note count and accent count in the drawer. Export decisions from Details. The snapshot's performance object contains local overrides keyed by section number. Copy confirmed values to style, expected_notes and expected_accents in the next manifest. Browser annotations never silently rerender a candidate. Remember to preserve decisions before clearing site storage. Guitar and bass studios produce listening copies and reproducible sample maps. The dry drum delivery command cannot consume these previews.

## Across reviews

Only rank reports sharing a song timeline. With at least three matches the rank uses departure from that section's median. With fewer matches it uses the raw difference. Inspect missing comparisons in the full report. A result is a listening prompt.

```sh
uv run --locked scripts/band.py rank /audio/bass/analysis.json /audio/guitar/analysis.json
uv run --locked scripts/band.py annotate /audio/take.json /audio/snapshot.json answer-v2 /audio/next.json
```

The annotation command takes the original manifest, an exported snapshot from that project, a fresh storage key and a new destination. It carries over performance labels only. Confirm the landmarks and regenerate a new studio before listening.
