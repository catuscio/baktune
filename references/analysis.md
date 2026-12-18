# Analyze a constant-tempo performance

Start with common-origin exports from the current arrangement. Check region offsets, leading silence, file lengths, sample rates and a known shared transient. Equal lengths alone cannot confirm alignment. Keep the input JSON and the new output directory outside this repository.

```json
{
  "bpm": 96,
  "beats": 4,
  "downbeat_sec": 0.5,
  "tracks": {
    "kick": ["Kick.wav"],
    "snare": ["Snare Top.wav"],
    "bottom": ["Snare Bottom.wav"],
    "tom": ["Floor.wav"],
    "oh": ["OH L.wav", "OH R.wav"],
    "rhythm": ["Rhythm.wav"],
    "lead": ["Lead.wav"],
    "bass": ["Bass.wav"]
  }
}
```

Paths resolve relative to the JSON file. Omit absent roles. Select at least one confirmed drum recording. All drum files must have identical rates and frame counts. Keep common-origin exports, including the leading silence.

- Each role takes a list in the order you confirm. Two kicks become `kick1` and `kick2`. These tags identify recordings. They do not establish that two strokes occurred.
- Use `hat`, `ride`, `oh` and `room` for dedicated hi-hat, ride, overhead or room recordings. `SNR_T` and `SNR_B` suggest snare top and bottom. Confirm roles and membership with the musician. Use `drum` for a confirmed part of the take when the microphone is unknown. Leave an unidentified file unselected.
- Additional references can use `guitar`, `vocal` and `backing`. Keep independent takes separate. Confirm which performance to follow for this passage.
- When a close source is available, the detector can reserve other channels for corroboration. For example, a snare bottom with a top does not add another snare lane. Review the actual source names and detected attacks.

`beats` counts quarter notes per bar. `downbeat_sec` is the file time of bar 1, even when drums enter much later. For changing tempo, compound meter or swing, work from real beat locations instead of scoring a fixed grid.

```sh
uv run --locked scripts/analyze.py /path/to/song.json /path/to/new-analysis
```

## Read the output

Check `sources` and `warnings` in `summary.json` first. In `hits.csv`, seconds are file time, bars and beats start at one, and `sub` is 1/e/&/a. For eighth notes start with 1 and &. `vs_grid_ms` refers to the closest sixteenth. Other signed differences subtract the reference attack from the drum attack.

The detector combines spectral changes at several resolutions with an envelope check and refines attack times on the waveform. Its analysis step is about 2 ms. It looks for the strongest reference near the same grid point, within 85 ms or 45% of a sixteenth, whichever is smaller. Inspect events at grid boundaries, wide double tracks and split guitars. Bass within 15 ms of the kick is a reason to check their relationship.

For drum evidence and proposed shifts, add top-level `"instrument": "drums"` and set `"referenceRole": "rhythm"` if the rhythm track is the chosen reference. Without `instrument`, the CLI retains the legacy columns. Multi-mic evidence groups likely observations of the same stroke while preserving arrival times. The planner matches attacks in order and may skip references. Its `matched_sample` can differ from the reference used for a grid-cell comparison. Read the [event fields](listening.md#reading-the-result) before proposing anything. The CLI alone does not run optional models.

`listen_bars` ranks distinct sixteenth positions where the rhythm and lead references agree within 25 ms and drums differ from both by at least 35 ms in the same direction. Inspect multiple attacks separately. These are screening defaults. When a guitar is absent, inspect the remaining references even if the ranking is empty.

`cymbal_only` marks overhead high-frequency candidates away from prominent close hits. Weak ghosts can disappear and bleed can look like an extra stroke. Compare the timbre and repeated pattern. `polarity` summarizes band energy after strong attacks with the comparison channel inverted versus unchanged. Stereo pairs include separate .L and .R measurements and a check between the two sides. Positive means more energy after inversion. This can flag cancellation during a mono fold. Never change polarity from these numbers alone. Report band, sample count, median and count of increases. Zero observations give no verdict. Follow [polarity listening](logic.md).
