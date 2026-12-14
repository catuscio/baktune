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

- Detect attacks independently in source and edit. Match predicted locations to observed ones. Inspect `missing`, `extra` and `edge` against both waveforms. Threshold crossings and spill can look like added or missing notes.
- Check individual lanes and `combined.events`, which groups simultaneous mic events. Each row holds original ms, edited ms and sources. Listen across the preceding hit, first hit of the run, last hit and landing. `run_gap_beats` and `min_hits` control grouping. Neighbor intervals outside runs also matter. Review order reversals and changes exceeding both `change_pct` and `min_change_ms`.
- Give each motif a name, lane sequence or beat intervals, and optionally `tolerance_beats`. A wildcard `*` matches any hit. A sequence of N hits requires N−1 intervals. Search subsequences inside longer runs. Treat alternating gaps, acceleration and deceleration as hypotheses. See [player intent](performance.md).
- `click_mics` compares second differences with both sources. `repeat_ms` estimates repeated material outside the fade when delay increases. `repeat_corr` measures high-band overhead similarity. Check `fade_db` against reference energy and `relative_pair_db` for changes in summed energy relative to individual channels. Confirm low-frequency outliers over longer windows and in mono. `clipping` lists runs at the PCM rails. Separate existing contacts from new ones.
- `dry_report.py` returns a nonzero status for a failed map or listed attack and seam warnings. Inspect the detailed clipping, pair and decay data even when the map passes. Check output files again after every change.

## Try another seam

With editing authorized, use `uv run --locked scripts/refine_edges.py group.json fills.json NEW_DIR` on a closed sample map with complete source handles. Repeat the checks on the new group. Revert or reposition any edit that catches an attack or creates a new warning. Preserve inseparable simultaneous hits together. For newly opened space see [gap handling](gaps.md).

Inspect touching sections in the assembled context, including both sides of each join. Compare the actual DAW bounce, mono fold-down and unmodified polarity separately. Add reproducible cases to the tests, then run `uv run --locked python -m unittest discover -s scripts`.
