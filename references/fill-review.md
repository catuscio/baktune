# Audit fills and seams

Start with an aligned, mono PCM24 [group](review.md#common-edit-map) at 32 kHz or higher. Check the full dry group before interpreting any detection. Work only on authorized copies.

## Configure the detector

Adapt [fill-example.json](fill-example.json) to this recording. Each lane has a zero-based index in `pairs`, a band in Hz, a minimum detection gap in ms and a floor relative to strong source attacks. Test a shorter gap separately for flams. Keep overhead cymbal evidence out of the combined sequence with `sequence: false`.

Tempo is in quarter notes per minute. For a stepped tempo map use increasing `tempo_ms` rows of file milliseconds and BPM beginning at zero. Approximate ramps carefully or supply measured slot times. Define `durations` in quarter notes and `fit` as a relative tolerance. Leave unmatched intervals free.

## Run the screens

```sh
uv run --locked scripts/fill_audit.py group.json rules.json > fills.json
uv run --locked scripts/seam_audit.py group.json > seams.json
uv run --locked scripts/dry_report.py group.json rules.json > report.json
```

- In new Python previews, **Hits → Repeated audio** (`reused`) means two unmixed spans copy the same changing source frames, even without a detected hit. **Repeated hit** (`repeat`) takes priority when the attack screen fires. Inspect both fades and the decay between them. The cue alone does not establish an audible double hit or change a decision.
- Detect attacks independently in source and edit. Match predicted locations to observed ones. Inspect `missing`, `extra` and `edge` against both waveforms. Threshold crossings and spill can look like added or missing notes.
- Check individual lanes and `combined.events`, which groups simultaneous mic events. Each row holds original ms, edited ms and sources. Listen across the preceding hit, first hit of the run, last hit and landing. `run_gap_beats` and `min_hits` control grouping. Neighbor intervals outside runs also matter. Review order reversals and changes exceeding both `change_pct` and `min_change_ms`.
- Give each motif a name, lane sequence or beat intervals, and optionally `tolerance_beats`. A wildcard `*` matches any hit. A sequence of N hits requires N−1 intervals. Search subsequences inside longer runs. Treat alternating gaps, acceleration and deceleration as hypotheses. See [player intent](performance.md).
- `click_mics` compares second differences with both sources. `repeat_ms` estimates repeated material outside the fade when delay increases. `repeat_corr` measures high-band overhead similarity. Check `fade_db` against reference energy and `relative_pair_db` for changes in summed energy relative to individual channels. Confirm low-frequency outliers over longer windows and in mono. `clipping` lists runs at the PCM rails. Separate existing contacts from new ones.
- `dry_report.py` returns a nonzero status for a failed map or listed attack and seam warnings. Inspect the detailed clipping, pair and decay data even when the map passes. Check output files again after every change.

### Check a short cancellation over longer windows

Run `uv run --locked scripts/dry_report.py group.json rules.json --phase-windows`
to compare every mic pair over 60 and 100 ms around the center of each fade.
The optional check reads the dry WAVs. It uses every edit in the window,
including the return to zero delay. For 45–180, 130–350 and 5,000–15,000 Hz,
it compares the power of the sum divided by the sum of the two channel
powers with the same ratio for the weighted source arms.

`phase_windows.warnings` lists drops of at least 3 dB with a clip-local
frame and zero-based channel pair. A warning, incomplete window or absence
of any measurable pairs on an edited take requests review. `weak` counts
comparisons excluded for low power (−100 dBFS or lower on either side)
or a near-null reference sum. A single loud mic can dominate the ratio.
Listen for changes in mono and check the actual stereo mix. This screen
cannot certify phase or decide whether to invert a mic.

### Check decays near a moved hit

Add `--decay-context` to `dry_report.py`, alone or with `--phase-windows`.
For each tom (45–180 Hz) and overhead (5–15 kHz), the check maps source
power through the neighboring edits before averaging it over 12 and 60 ms.
This avoids counting a nearby hit on the unused side of a fade.
The original `tom_windows` values remain available.

`decay_context.warnings` lists drops of 3 dB or more against an active
reference above −65 dBFS. Listen at `(frame + offset_samples) / rate`
seconds into the clip. Short warnings include the lowest 24 and 60 ms
changes near the same join. Those minima can occur at different times.
`overlap_db` compares the power of the combined fade contributions with
the sum of their individual powers on the same microphone. Negative values
indicate partial cancellation. `similarity` is their normalized dot product.
Both are null if either contribution has negligible energy.

`weak` counts windows without an active reference. Warnings, incomplete
context, or no measurements on an edited take request review. A brief dip
does not establish an audible cut. Both checks leave the audio and
approval state untouched.

## Try another seam

With editing authorized, use `uv run --locked scripts/refine_edges.py group.json fills.json NEW_DIR` on a closed sample map with complete source handles. Repeat the checks on the new group. Revert or reposition any edit that catches an attack or creates a new warning. Preserve inseparable simultaneous hits together. For newly opened space see [gap handling](gaps.md).

Inspect touching sections in the assembled context, including both sides of each join. Compare the actual DAW bounce, mono fold-down and unmodified polarity separately. Add reproducible cases to the tests, then run `uv run --locked python -m unittest discover -s scripts`.
